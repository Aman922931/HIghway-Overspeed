import os
from pathlib import Path
from dotenv import load_dotenv
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')

def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {'1','true','yes','on'}

def load_config() -> dict:
    return {
        'HOST': os.getenv('FLASK_HOST','0.0.0.0'),
        'PORT': int(os.getenv('FLASK_PORT','5000')),
        'DEBUG': _bool('FLASK_DEBUG',False),
        'SECRET_KEY': os.getenv('SECRET_KEY','local-dev-secret'),
        'BASE_DIR': BASE_DIR,
        'DB_PATH': str(BASE_DIR/'storage'/'project.db'),
        'UPLOAD_DIR': str(BASE_DIR/'storage'/'uploads'),
        'OUTPUT_DIR': str(BASE_DIR/'storage'/'output'),
        'CHALLAN_DIR': str(BASE_DIR/'storage'/'challans'),
        'YOLO_MODEL': os.getenv('YOLO_MODEL','yolo26n.pt'),
        'YOLO_CONF': float(os.getenv('YOLO_CONF','0.35')),
        'YOLO_IMGSZ': int(os.getenv('YOLO_IMGSZ','640')),
        'CAMERA_INDEX': int(os.getenv('CAMERA_INDEX','0')),
        'MAX_UPLOAD_MB': int(os.getenv('MAX_UPLOAD_MB','500')),
        'SMTP_ENABLED': _bool('SMTP_ENABLED',False),
        'SMTP_HOST': os.getenv('SMTP_HOST','smtp.gmail.com'),
        'SMTP_PORT': int(os.getenv('SMTP_PORT','587')),
        'SMTP_USERNAME': os.getenv('SMTP_USERNAME',''),
        'SMTP_PASSWORD': os.getenv('SMTP_PASSWORD',''),
        'SMTP_FROM': os.getenv('SMTP_FROM',''),
        'SMS_GATEWAY_ENABLED': _bool('SMS_GATEWAY_ENABLED',False),
        'SMS_GATEWAY_URL': os.getenv('SMS_GATEWAY_URL',''),
        'SMS_GATEWAY_TOKEN': os.getenv('SMS_GATEWAY_TOKEN','change-me'),
        'PLATE_OCR_ENABLED': _bool('PLATE_OCR_ENABLED',False),
        'PLATE_OCR_LANGS': os.getenv('PLATE_OCR_LANGS','en'),
        'NTFY_ENABLED': _bool('NTFY_ENABLED',False),
        'NTFY_TOPIC': os.getenv('NTFY_TOPIC',''),
        'NTFY_SERVER': os.getenv('NTFY_SERVER','https://ntfy.sh').rstrip('/'),
    }
