from __future__ import annotations
import re
from pathlib import Path
from threading import Lock
from flask import Blueprint,current_app,render_template,request,jsonify,Response,send_file,url_for
from werkzeug.utils import secure_filename
from .database import (get_settings,set_settings,stats,list_vehicles,list_violations,update_vehicle_owner,get_vehicle,
                        update_pending_violations_contacts,get_violation,update_violation_challan,create_violation,
                        mark_notification_sent,enqueue_sms,set_sms_status)
from .detector import SpeedDetector
from .challan import build_challan
from .notifications import send_email,send_sms_gateway,send_ntfy

bp=Blueprint('main',__name__); _detector=None; _lock=Lock()

def detector():
    global _detector
    with _lock:
        if _detector is None:
            cfg=current_app.config; app=current_app._get_current_object()
            _detector=SpeedDetector(cfg,cfg['DB_PATH'],cfg['OUTPUT_DIR'],lambda e:_build_challan_for_app(app,e))
            _detector.set_settings_provider(lambda:get_settings(cfg['DB_PATH']))
            _detector.set_event_callback(lambda e:_on_event_for_app(app,e))
        return _detector

def _build_challan_for_app(app,event):
    cfg=app.config; no=f"QC-{event['violation_id']:06d}"; path=Path(cfg['CHALLAN_DIR'])/f"{no}.pdf"
    ev=dict(event); ev['challan_no']=no; return build_challan(str(path),ev)

def _sms_text(event):
    plate=event.get('plate') or f"V-{event['track_id']:04d}"
    return (f"🚨 Traffic Alert!\nPlate: {plate}\nSpeed: {float(event['speed']):.2f} km/h\nFine: ₹{float(event['fine']):.0f}\n"
            f"Limit: {float(event['speed_limit']):.0f} km/h\nChallan: QC-{int(event['violation_id']):06d}")

def _on_event_for_app(app,event):
    cfg=app.config; vid=event['violation_id']; email_ok=sms_ok=False
    subject=f"Traffic Alert – {event.get('plate') or 'V-'+format(event['track_id'],'04d')}"
    body=_sms_text(event)+f"\n\nVehicle type: {event['vehicle_type']}\nDetected: {event['timestamp']}"
    existing=get_violation(cfg['DB_PATH'], vid) or {}
    if event.get('email') and not existing.get('email_sent'):
        email_ok,_=send_email(cfg,event['email'],subject,body,event.get('challan_path'))
    if event.get('mobile') and cfg.get('SMS_GATEWAY_ENABLED') and not existing.get('sms_sent'):
        outbox=enqueue_sms(cfg,vid,event['mobile'],body)
        sms_ok,msg=send_sms_gateway(cfg,event['mobile'],body)
        set_sms_status(cfg['DB_PATH'],outbox,'sent' if sms_ok else 'failed','' if sms_ok else msg)
    if cfg.get('NTFY_ENABLED') and event.get('owner_name'):
        send_ntfy(cfg,subject,body)
    mark_notification_sent(cfg['DB_PATH'],vid,email=email_ok,sms=sms_ok)

@bp.get('/')
def dashboard(): return render_template('dashboard.html',settings=get_settings(current_app.config['DB_PATH']))

@bp.post('/api/settings')
def save_settings():
    data=request.get_json(force=True); allowed=['speed_limit','distance_meters','line1_percent','line2_percent','fine_amount']; set_settings(current_app.config['DB_PATH'],{k:data[k] for k in allowed if k in data}); return jsonify(ok=True,settings=get_settings(current_app.config['DB_PATH']))

@bp.get('/api/stats')
def api_stats():
    payload=stats(current_app.config['DB_PATH']); payload['detector']=detector().state.current_stats; return jsonify(payload)

@bp.get('/api/vehicles')
def api_vehicles(): return jsonify(list_vehicles(current_app.config['DB_PATH']))

@bp.get('/api/violations')
def api_violations():
    rows=list_violations(current_app.config['DB_PATH'])
    for r in rows: r['challan_url']=url_for('main.download_challan',violation_id=r['id']) if r.get('challan_path') else None
    return jsonify(rows)

def _clean_mobile(s): return re.sub(r'[^0-9+]','',str(s or '').strip())

def _parse_track_id(value):
    raw=str(value or '').strip().upper(); raw=raw[2:] if raw.startswith('V-') else raw
    return int(raw) if raw.isdigit() else None

@bp.post('/api/vehicles/<track_id>/owner')
def save_owner(track_id):
    data=request.get_json(force=True); parsed=_parse_track_id(data.get('vehicle_id') or track_id)
    if parsed is None: return jsonify(ok=False,error='Vehicle ID must be V-0051 or 51.'),400
    track_id=parsed; app=current_app._get_current_object(); db=app.config['DB_PATH']; vehicle=get_vehicle(db,track_id)
    if not vehicle: return jsonify(ok=False,error=f'Vehicle V-{track_id:04d} was not found.'),404
    owner=str(data.get('owner_name','')).strip(); email=str(data.get('email','')).strip(); mobile=_clean_mobile(data.get('mobile','')); plate=str(data.get('plate','')).strip().upper()
    update_vehicle_owner(db,track_id,owner,email,mobile,plate)
    pending=update_pending_violations_contacts(db,track_id,owner,email,mobile,plate)
    notified=[]
    for vid in pending:
        row=get_violation(db,vid)
        if not row: continue
        event=dict(row); event['challan_path']=_build_challan_for_app(app,event); update_violation_challan(db,vid,event['challan_path']); _on_event_for_app(app,event)
        refreshed=get_violation(db,vid); notified.append({'violation_id':vid,'sms_sent':bool(refreshed.get('sms_sent')) if refreshed else False,'email_sent':bool(refreshed.get('email_sent')) if refreshed else False})
    return jsonify(ok=True,vehicle=get_vehicle(db,track_id),notified_pending=notified)

@bp.post('/api/start-camera')
def start_camera(): detector().start(current_app.config['CAMERA_INDEX'],'laptop-camera'); return jsonify(ok=True)

@bp.post('/api/stop')
def stop_detector(): detector().stop(); return jsonify(ok=True)

@bp.post('/api/upload')
def upload_video():
    f=request.files.get('video')
    if not f or not f.filename: return jsonify(ok=False,error='No video selected'),400
    name=secure_filename(f.filename)
    if not name: return jsonify(ok=False,error='Invalid filename'),400
    path=Path(current_app.config['UPLOAD_DIR'])/name; f.save(path); detector().start(str(path),name); return jsonify(ok=True,filename=name)

@bp.get('/video_feed')
def video_feed():
    def gen():
        import time
        while True:
            frame=detector().latest_jpeg()
            if frame: yield b'--frame\r\nContent-Type: image/jpeg\r\nCache-Control: no-cache\r\n\r\n'+frame+b'\r\n'
            time.sleep(.04)
    return Response(gen(),mimetype='multipart/x-mixed-replace; boundary=frame')

@bp.get('/challans/<int:violation_id>')
def download_challan(violation_id):
    row=get_violation(current_app.config['DB_PATH'],violation_id)
    if not row or not row.get('challan_path') or not Path(row['challan_path']).exists(): return jsonify(error='Challan not available'),404
    p=Path(row['challan_path']); return send_file(p,as_attachment=True,download_name=p.name,mimetype='application/pdf')

@bp.post('/api/test-sms')
def test_sms():
    cfg=current_app.config; data=request.get_json(force=True); mobile=_clean_mobile(data.get('mobile','')); 
    if not mobile: return jsonify(ok=False,error='Enter a mobile number.'),400
    msg='🚨 Traffic Alert!\nPlate: TEST1234\nSpeed: 78.00 km/h\nFine: ₹1,000\nLimit: 60 km/h\nChallan: QC-TEST'
    ok,detail=send_sms_gateway(cfg,mobile,msg); return jsonify(ok=ok,message=detail),(200 if ok else 502)

@bp.post('/api/test-email')
def test_email():
    cfg=current_app.config; data=request.get_json(force=True); to=str(data.get('email','')).strip()
    if not to: return jsonify(ok=False,error='Enter a test email address.'),400
    ok,detail=send_email(cfg,to,'Highway Overspeed Control — Test','This is a real-time email test from your laptop project.')
    return jsonify(ok=ok,message=detail),(200 if ok else 502)

@bp.post('/api/test-alert')
def test_alert():
    db=current_app.config['DB_PATH']; s=get_settings(db); limit=float(s.get('speed_limit',60)); fine=float(s.get('fine_amount',1000))
    from datetime import datetime,timezone
    vid=create_violation(db,999,'car',78.0,limit,fine,'Demo Recipient','','',plate='TEST1234'); event={'violation_id':vid,'track_id':999,'vehicle_type':'car','plate':'TEST1234','speed':78.0,'speed_limit':limit,'fine':fine,'timestamp':datetime.now(timezone.utc).isoformat(),'owner_name':'Demo Recipient','email':'','mobile':''}
    app=current_app._get_current_object(); event['challan_path']=_build_challan_for_app(app,event); update_violation_challan(db,vid,event['challan_path']); detector().state.current_stats['last_event']=event; return jsonify(ok=True,event=event)
