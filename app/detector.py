from __future__ import annotations
import cv2, time, threading
from dataclasses import dataclass, field
from pathlib import Path
from datetime import datetime, timezone
from typing import Callable
from ultralytics import YOLO
from .plate_ocr import PlateReader
from .database import upsert_vehicle, get_vehicle, create_violation

VEHICLE_CLASSES={2:'car',3:'motorcycle',5:'bus',7:'truck'}

@dataclass
class TrackState:
    first_line_time: float|None=None
    last_center_y: float|None=None
    speed_kmh: float=0.0
    violation_created: bool=False
    plate: str=''
    ocr_attempted: bool=False

@dataclass
class DetectorState:
    running=False
    last_jpeg: bytes|None=None
    current_stats: dict=field(default_factory=lambda: {'active_tracks':0,'processed_frames':0,'source':'','error':'','output_path':'','last_event':None})

class SpeedDetector:
    def __init__(self, config, db_path: str, output_dir: str, challan_service: Callable[[dict],str]):
        self.config=config; self.db_path=db_path; self.output_dir=Path(output_dir); self.output_dir.mkdir(parents=True,exist_ok=True)
        self.model=YOLO(config['YOLO_MODEL']); self.state=DetectorState(); self.thread=None
        self.track_states={}; self.crossed=set(); self.settings_provider=None; self.challan_service=challan_service; self.event_callback=None
        self.plate_reader=PlateReader(bool(config.get('PLATE_OCR_ENABLED')), str(config.get('PLATE_OCR_LANGS','en')).split(','))

    def set_settings_provider(self, fn): self.settings_provider=fn
    def set_event_callback(self, fn): self.event_callback=fn
    def latest_jpeg(self): return self.state.last_jpeg

    def start(self, source, source_name='source'):
        self.stop(); self.track_states.clear(); self.crossed.clear()
        self.state=DetectorState(running=True,current_stats={'active_tracks':0,'processed_frames':0,'source':source_name,'error':'','output_path':'','last_event':None})
        self.thread=threading.Thread(target=self._run,args=(source,),daemon=True); self.thread.start()

    def stop(self):
        self.state.running=False
        if self.thread and self.thread.is_alive(): self.thread.join(timeout=1.0)
        self.thread=None

    def _run(self, source):
        cap=None; writer=None
        try:
            is_file=not isinstance(source,int)
            cap=cv2.VideoCapture(source)
            if not cap.isOpened(): raise RuntimeError(f'Cannot open video source: {source}')
            fps=cap.get(cv2.CAP_PROP_FPS) or 30.0; frame_index=0
            w=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1280); h=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 720)
            out_name=f"output_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"; output_path=self.output_dir/out_name
            writer=cv2.VideoWriter(str(output_path),cv2.VideoWriter_fourcc(*'mp4v'),fps,(w,h))
            while self.state.running:
                ok,frame=cap.read()
                if not ok: break
                source_time=(frame_index/fps) if is_file and fps>0 else time.monotonic()
                annotated=self._process_frame(frame,source_time)
                frame_index+=1; writer.write(annotated)
                success,jpg=cv2.imencode('.jpg',annotated,[cv2.IMWRITE_JPEG_QUALITY,82])
                if success: self.state.last_jpeg=jpg.tobytes()
                self.state.current_stats['processed_frames']+=1
            self.state.current_stats['output_path']=str(output_path)
        except Exception as exc:
            self.state.current_stats['error']=str(exc)
        finally:
            if cap: cap.release()
            if writer: writer.release()
            self.state.running=False

    def _process_frame(self, frame, source_time=None):
        settings=self.settings_provider() if self.settings_provider else {}
        limit=float(settings.get('speed_limit',60)); distance=float(settings.get('distance_meters',15))
        p1=float(settings.get('line1_percent',45)); p2=float(settings.get('line2_percent',60)); fine=float(settings.get('fine_amount',1000))
        h,w=frame.shape[:2]; y1=int(h*p1/100); y2=int(h*p2/100); now=source_time if source_time is not None else time.monotonic()
        cv2.line(frame,(0,y1),(w,y1),(255,191,0),2); cv2.line(frame,(0,y2),(w,y2),(255,191,0),2)
        cv2.putText(frame,f'LINE 1 ({p1:.0f}%)',(15,max(24,y1-8)),0,.55,(255,191,0),2)
        cv2.putText(frame,f'LINE 2 ({p2:.0f}%) | {distance:.1f} m',(15,max(24,y2-8)),0,.55,(255,191,0),2)
        results=self.model.track(frame,persist=True,conf=self.config['YOLO_CONF'],imgsz=self.config['YOLO_IMGSZ'],classes=list(VEHICLE_CLASSES.keys()),verbose=False)
        r=results[0]; ids=r.boxes.id; boxes=r.boxes.xyxy.cpu().numpy() if r.boxes.xyxy is not None else []
        classes=r.boxes.cls.cpu().numpy().astype(int) if r.boxes.cls is not None else []; tids=ids.cpu().numpy().astype(int) if ids is not None else []
        active=0
        for i,box in enumerate(boxes):
            if i>=len(tids): continue
            tid=int(tids[i]); cls=int(classes[i]); vtype=VEHICLE_CLASSES.get(cls,'vehicle'); x1,x2=int(box[0]),int(box[2]); yy1,yy2=int(box[1]),int(box[3]); cx=(x1+x2)//2; cy=(yy1+yy2)//2
            st=self.track_states.setdefault(tid,TrackState()); prev=st.last_center_y; active+=1
            if prev is not None and st.first_line_time is None:
                down=cy>prev; up=cy<prev
                if ((prev<y1<=cy and y2>y1 and down) or (prev>y1>=cy and y2<y1 and up)): st.first_line_time=now
            if st.first_line_time is not None and tid not in self.crossed:
                passed=((prev is not None and prev<y2<=cy and y2>y1) or (prev is not None and prev>y2>=cy and y2<y1))
                if passed:
                    elapsed=now-st.first_line_time
                    if elapsed>0.15:
                        speed=distance/elapsed*3.6; st.speed_kmh=speed; self.crossed.add(tid)
                        if self.plate_reader.enabled and not st.ocr_attempted:
                            st.ocr_attempted=True; st.plate=self.plate_reader.read(frame,box)
                        upsert_vehicle(self.db_path,tid,vtype,speed,speed>limit,st.plate)
                        if speed>limit and not st.violation_created:
                            st.violation_created=True; self._raise_violation(tid,vtype,speed,limit,fine,st.plate)
                    else: st.first_line_time=None
            st.last_center_y=cy
            if st.plate: plate_text=f' | {st.plate}'
            else: plate_text=''
            overspeed=st.speed_kmh>limit
            c=(0,0,255) if overspeed else (0,200,0)
            cv2.rectangle(frame,(x1,yy1),(x2,yy2),c,2)
            label=f'ID V-{tid:04d} | {vtype} | {st.speed_kmh:.1f} km/h{plate_text}'
            if overspeed: label+=' | OVERSPEED'
            cv2.putText(frame,label,(x1,max(20,yy1-8)),0,.52,c,2)
        self.state.current_stats['active_tracks']=active
        return frame

    def _raise_violation(self,tid,vtype,speed,limit,fine,plate=''):
        vehicle=get_vehicle(self.db_path,tid) or {}
        event={'track_id':tid,'vehicle_type':vtype,'plate':plate or vehicle.get('plate',''),'speed':round(speed,1),'speed_limit':round(limit,1),'fine':round(fine,2),'timestamp':datetime.now(timezone.utc).isoformat(),'owner_name':vehicle.get('owner_name',''),'email':vehicle.get('email',''),'mobile':vehicle.get('mobile','')}
        vid=create_violation(self.db_path,tid,vtype,speed,limit,fine,event['owner_name'],event['email'],event['mobile'],plate=event['plate'])
        event['violation_id']=vid
        try: event['challan_path']=self.challan_service(event)
        except Exception as exc: event['challan_error']=str(exc)
        self.state.current_stats['last_event']=event
        if self.event_callback: self.event_callback(event)
