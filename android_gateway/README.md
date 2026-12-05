# Android SIM SMS Gateway (Termux + Termux:API)

This is the **real SMS** path for the project. Your Android phone stays on the same Wi-Fi as the laptop. The laptop sends an HTTP request to the phone, and the phone invokes `termux-sms-send`, so the **phone's own SIM/carrier** sends the SMS.

## 1. Install Termux and Termux:API

Use the official Termux distribution source (F-Droid/GitHub release as appropriate for your device) and install:

- Termux
- Termux:API

Open Termux and grant Termux/Termux:API the requested SMS permission.

## 2. Copy this folder to the phone

Copy `gateway_server.py`, `requirements.txt`, and `start_gateway.sh` into a directory in Termux, for example:

```bash
mkdir -p ~/overspeed_gateway
cd ~/overspeed_gateway
```

## 3. Install dependencies

```bash
pkg update
pkg install python termux-api
pip install -r requirements.txt
```

## 4. Create a strong shared token

```bash
export SMS_GATEWAY_TOKEN='CHANGE_THIS_TO_A_LONG_RANDOM_TOKEN'
```

For a dual-SIM phone, you may optionally choose the SIM slot:

```bash
export SMS_SIM_SLOT=0
```

or

```bash
export SMS_SIM_SLOT=1
```

## 5. Start the gateway

```bash
python gateway_server.py
```

You should see:

```text
SMS gateway listening on 0.0.0.0:8080
```

## 6. Find the phone IP address

In Termux:

```bash
ip -4 addr show wlan0
```

Look for an address like:

```text
192.168.1.50
```

## 7. Test from the laptop

Open a browser on the laptop and visit:

```text
http://192.168.1.50:8080/health
```

It should return JSON containing `"ok":true`.

## 8. Connect the laptop project

In the laptop project's `.env`:

```env
SMS_GATEWAY_ENABLED=true
SMS_GATEWAY_URL=http://192.168.1.50:8080/send-sms
SMS_GATEWAY_TOKEN=CHANGE_THIS_TO_A_LONG_RANDOM_TOKEN
```

Use the **same token** on both the phone and laptop.

Restart the laptop project.

## 9. Test a real SMS

In the dashboard, enter your test phone number and press:

**Test Real SMS**

The Android phone should invoke its normal SMS service and the recipient should receive a standard SMS in the Messages app.

## Troubleshooting

**Unauthorized:** the token differs between laptop and phone.

**Connection refused:** phone and laptop are not on the same network, port 8080 is blocked, or the gateway script is not running.

**termux-sms-send not found:** install `termux-api` in Termux and install the Termux:API Android app.

**SMS permission denied:** enable SMS permission for the Termux/Termux:API components in Android settings.

**Wrong SIM:** set `SMS_SIM_SLOT=0` or `1` and restart the gateway.

**Carrier charges:** the project and gateway have no paid SMS API, but the actual SMS still uses your mobile carrier's SMS service and therefore depends on your SIM/plan.
