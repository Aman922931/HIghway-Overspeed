# Highway Overspeed Detection + Quick Challan (End-to-End Major Project)

This is a local academic prototype for:

**Laptop webcam / raw video → YOLO vehicle detection & tracking → calibrated speed estimation → green/red boxes → overspeed popup → optional ANPR/plate entry → recipient details → PDF quick challan → real SMS via an Android phone's SIM → email with PDF → dashboard.**

> This is an academic prototype, not a government enforcement system. Speed and plate accuracy depend on camera placement, calibration, video quality, and validation.

## 1. Laptop setup (Windows + VS Code)

Open this folder in VS Code.

### Create virtual environment

```powershell
python -m venv .venv
.venv\Scripts\activate
```

### Install packages

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Start

```powershell
python run.py
```

Open:

```text
http://127.0.0.1:5000
```

The server binds to `0.0.0.0` so another device on your LAN can also reach it if Windows Firewall permits the port. Keep the laptop and phone on the same Wi-Fi for the SMS gateway.

## 2. Real SMS exactly like the user's example

A Python laptop program cannot universally send a free carrier SMS by itself. This project therefore uses a **local Android SIM gateway**:

1. Android phone has a SIM.
2. Termux + Termux:API run a tiny HTTP server on the phone.
3. Laptop sends the SMS text to the phone over the local network.
4. `termux-sms-send` asks the phone to send a normal SMS through its SIM.
5. The recipient receives it in the ordinary Messages/SMS app.

See `android_gateway/README.md`.

### Example SMS

```text
🚨 Traffic Alert!
Plate: KA01AB1234
Speed: 78.00 km/h
Fine: ₹1000
Limit: 60 km/h
Challan: QC-000023
```

The project uses **no paid SMS API** in this path. The actual carrier SMS may still consume SMS allowance or incur carrier charges depending on the SIM plan.

## 3. Configure the laptop SMS gateway

Copy:

```text
.env.example -> .env
```

Set:

```env
SMS_GATEWAY_ENABLED=true
SMS_GATEWAY_URL=http://PHONE_IP:8080/send-sms
SMS_GATEWAY_TOKEN=THE_SAME_LONG_RANDOM_TOKEN_AS_ON_PHONE
```

Example:

```env
SMS_GATEWAY_URL=http://192.168.1.50:8080/send-sms
```

Restart `python run.py` after editing `.env`.

## 4. Email with PDF challan (optional)

For Gmail, turn on 2-step verification and create an App Password. Then configure:

```env
SMTP_ENABLED=true
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=yourgmail@gmail.com
SMTP_PASSWORD=your_app_password
SMTP_FROM=yourgmail@gmail.com
```

When a violation has an email address, the project sends an email and attaches the generated PDF challan.

## 5. Plate / ANPR

The tracking ID (`V-0051`) is an internal object ID. It is **not** the registration plate.

The dashboard therefore keeps both:

- Vehicle ID: `V-0051`
- Plate: `KA01AB1234`

Optional OCR can be enabled:

```env
PLATE_OCR_ENABLED=true
```

and install EasyOCR:

```powershell
pip install easyocr
```

The included OCR is best-effort because plate recognition on arbitrary video needs a camera-specific detector/model and good resolution. The dashboard lets you manually correct/enter the plate, which is saved to the database and used on the challan/SMS.

## 6. Speed calibration

Configure:

- Speed limit, e.g. `60 km/h`
- Line 1 and Line 2 positions as percentages of image height
- Physical distance between the two lines in meters
- Fine amount

The prototype estimates:

```text
speed_kmh = distance_meters / elapsed_seconds * 3.6
```

This is intentionally based on two virtual measurement lines and a real-world distance, not a fake pixel-to-km/h conversion.

## 7. Using the camera

1. Open the dashboard.
2. Set the speed limit and line calibration.
3. Press **Start Laptop Camera**.
4. Point the camera toward the road.
5. When a tracked vehicle crosses both lines, the speed is calculated.
6. If speed is above the limit, the box becomes red and the dashboard produces an overspeed event.
7. The browser shows an immediate popup.

## 8. Using a raw video

1. Choose a video under **Or process a raw video**.
2. Press **Upload & Process**.
3. The video is processed frame-by-frame and an annotated output video is saved under:

```text
storage/output/
```

Uploaded-video timing uses the source video's frame index/FPS for elapsed-time measurement rather than laptop processing time.

## 9. Attaching recipient details after detection

Click a Vehicle ID in **Vehicles crossed**, for example:

```text
V-0051
```

The form is filled automatically.

Enter:

```text
Plate: KA01AB1234
Recipient: Demo Owner
Email: person@example.com
Mobile: +91XXXXXXXXXX
```

Press:

**Save Details + Send Pending Alerts**

If the vehicle already caused an overspeed violation, the project creates/updates the challan and attempts the configured email/SMS channels immediately.

## 10. First SMS test

Do not wait for a real violation. First make sure the Android gateway is working:

1. Start the phone gateway.
2. Put your own test number into **Mobile number**.
3. Press **Test Real SMS**.
4. Verify the message in the phone's normal Messages app.

## 11. Demo popup without a highway video

You said you currently have no highway video. The dashboard therefore includes:

**Test Overspeed Popup**

It creates a demonstration violation + challan event so you can prove the dashboard/challan workflow without needing a road video.

For the actual ML speed test, a real road video or camera view with suitable calibration is still required.

## 12. Folder structure

```text
highway_overspeed_final/
│
├─ app/
│  ├─ detector.py
│  ├─ plate_ocr.py
│  ├─ database.py
│  ├─ notifications.py
│  ├─ challan.py
│  └─ routes.py
│
├─ android_gateway/
│  ├─ gateway_server.py
│  ├─ start_gateway.sh
│  ├─ requirements.txt
│  └─ README.md
│
├─ templates/
├─ static/
├─ storage/
├─ docs/ARCHITECTURE.md
├─ requirements.txt
├─ .env.example
└─ run.py
```

## 13. Troubleshooting

### `can't open file app.py`

This project starts with:

```powershell
python run.py
```

not `python app.py`.

### Camera does not open

Check Windows camera permission and try changing:

```env
CAMERA_INDEX=0
```

to `1` if your laptop has another camera device.

### No SMS

Check `/health` on the Android phone from the laptop:

```text
http://PHONE_IP:8080/health
```

Then check the token, Termux:API installation, SMS permission, phone IP, Wi-Fi, and SIM slot.

### Speed looks wrong

The most important setting is the physical distance between the virtual lines. Also keep the camera fixed and avoid severe perspective distortion.

### OCR is poor

This is expected for a generic best-effort OCR. Use a better license-plate detector/model or manually correct the plate from the dashboard for the academic prototype.

## 14. Security for a college demo

- Use a long random SMS gateway token.
- Keep the phone gateway on your private LAN.
- Do not expose port 8080 or Flask port 5000 directly to the public internet.
- Use dummy contact information during demonstrations where appropriate.
