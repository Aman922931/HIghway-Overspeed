#!/usr/bin/env python3
"""Free SIM-based SMS gateway for the project, intended to run inside Termux on Android.
The Android phone needs the Termux:API app and the phone's SIM. This server only accepts
messages from callers that know the shared token, then invokes termux-sms-send.
"""
from flask import Flask, request, jsonify
import os, re, subprocess, time

app=Flask(__name__)
TOKEN=os.environ.get('SMS_GATEWAY_TOKEN','change-this-token')
PORT=int(os.environ.get('SMS_GATEWAY_PORT','8080'))
SIM_SLOT=os.environ.get('SMS_SIM_SLOT','').strip()

def clean_phone(value):
    return re.sub(r'[^0-9+]', '', str(value or '').strip())

@app.get('/health')
def health():
    return jsonify(ok=True,service='android-sim-sms-gateway',time=time.time())

@app.post('/send-sms')
def send_sms():
    data=request.get_json(silent=True) or {}
    if data.get('token') != TOKEN:
        return jsonify(ok=False,error='Unauthorized'),401
    to=clean_phone(data.get('to'))
    message=str(data.get('message','')).strip()
    if not to or not message:
        return jsonify(ok=False,error='Both to and message are required'),400
    if not re.fullmatch(r'\+?[0-9]{7,15}',to):
        return jsonify(ok=False,error='Invalid mobile number'),400
    cmd=['termux-sms-send','-n',to]
    if SIM_SLOT:
        cmd += ['-s',SIM_SLOT]
    cmd += [message]
    try:
        proc=subprocess.run(cmd,capture_output=True,text=True,timeout=30)
        if proc.returncode != 0:
            return jsonify(ok=False,error=(proc.stderr or proc.stdout or 'termux-sms-send failed').strip()),502
        return jsonify(ok=True,message='SMS handed to the phone SIM',recipient=to)
    except FileNotFoundError:
        return jsonify(ok=False,error='termux-sms-send not found. Install Termux:API and the termux-api package.'),500
    except Exception as exc:
        return jsonify(ok=False,error=str(exc)),500

if __name__=='__main__':
    print(f'SMS gateway listening on 0.0.0.0:{PORT}')
    app.run(host='0.0.0.0',port=PORT,debug=False)
