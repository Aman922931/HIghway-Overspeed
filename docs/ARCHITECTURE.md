# End-to-end architecture

```text
Laptop webcam / raw video
          |
          v
   YOLO vehicle detection
          |
          v
      Tracking IDs
          |
          v
 Two calibrated virtual lines
          |
          v
  Speed = distance / time
          |
      +---+---+
      |       |
     <=60    >60
      |       |
    GREEN    RED + popup
              |
              v
       Plate OCR (optional)
       + manual correction
              |
              v
        Recipient database
              |
       +------+------+
       |             |
      PDF          Alerts
       |          +---+---+
       |         |       |
     Download   Email   Real SMS
                         |
                         v
                Android + SIM gateway
                         |
                         v
                    Normal SMS inbox
```

## Key engineering choice

The project does not infer km/h from pixels alone. Speed is estimated from the elapsed time between two virtual road lines whose physical separation you provide in meters. Camera perspective and scene calibration remain essential for a defensible speed estimate.

## Plate number

A vehicle tracking ID (`V-0051`) is not the registration plate. The project therefore keeps both fields. Optional EasyOCR can attempt to read a plate from the vehicle crop. For a strong major-project demo, the operator can correct/enter the plate in the dashboard after detection, which is also what appears on the challan/SMS.
