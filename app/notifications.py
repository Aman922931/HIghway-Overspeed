import smtplib
from email.message import EmailMessage
import requests


def send_email(config: dict, to_email: str, subject: str, body: str, attachment_path: str | None = None) -> tuple[bool, str]:
    if not config.get('SMTP_ENABLED'):
        return False, 'SMTP disabled'
    if not to_email:
        return False, 'No recipient email'
    try:
        msg = EmailMessage()
        msg['Subject'] = subject
        msg['From'] = config.get('SMTP_FROM') or config.get('SMTP_USERNAME')
        msg['To'] = to_email
        msg.set_content(body)
        if attachment_path:
            with open(attachment_path, 'rb') as f:
                data = f.read()
            msg.add_attachment(data, maintype='application', subtype='pdf', filename='quick_challan.pdf')
        with smtplib.SMTP(config['SMTP_HOST'], config['SMTP_PORT'], timeout=20) as server:
            server.starttls(); server.login(config['SMTP_USERNAME'], config['SMTP_PASSWORD']); server.send_message(msg)
        return True, 'Email sent'
    except Exception as exc:
        return False, str(exc)


def send_sms_gateway(config: dict, mobile: str, message: str) -> tuple[bool, str]:
    if not config.get('SMS_GATEWAY_ENABLED'):
        return False, 'Android SMS gateway disabled'
    url = str(config.get('SMS_GATEWAY_URL', '')).strip()
    token = str(config.get('SMS_GATEWAY_TOKEN', '')).strip()
    if not url or not token:
        return False, 'SMS gateway URL/token missing in .env'
    if not mobile:
        return False, 'No recipient mobile number'
    try:
        r = requests.post(url, json={'token': token, 'to': mobile, 'message': message}, timeout=25)
        r.raise_for_status()
        data = r.json() if r.content else {}
        if data.get('ok') is False:
            return False, data.get('error', 'Android gateway rejected SMS')
        return True, data.get('message', 'SMS handed to Android gateway')
    except Exception as exc:
        return False, str(exc)


def send_ntfy(config: dict, title: str, message: str) -> tuple[bool, str]:
    if not config.get('NTFY_ENABLED'):
        return False, 'ntfy disabled'
    topic = config.get('NTFY_TOPIC', '').strip()
    if not topic:
        return False, 'ntfy topic missing'
    try:
        url = f"{config.get('NTFY_SERVER', 'https://ntfy.sh').rstrip('/')}/{topic}"
        r = requests.post(url, data=message.encode('utf-8'), headers={'Title': title, 'Priority': 'urgent', 'Tags': 'rotating_light,car'}, timeout=15)
        r.raise_for_status(); return True, 'Mobile push sent'
    except Exception as exc:
        return False, str(exc)
