from __future__ import annotations
import re

class PlateReader:
    """Best-effort ANPR helper. It is optional because OCR accuracy depends heavily on camera angle/resolution."""
    def __init__(self, enabled: bool = False, languages: list[str] | None = None):
        self.enabled = enabled
        self.reader = None
        if not enabled:
            return
        try:
            import easyocr
            self.reader = easyocr.Reader(languages or ['en'], gpu=False, verbose=False)
        except Exception:
            self.reader = None
            self.enabled = False

    def read(self, frame, bbox) -> str:
        if not self.enabled or self.reader is None or frame is None:
            return ''
        try:
            h, w = frame.shape[:2]
            x1,y1,x2,y2 = [int(v) for v in bbox]
            pad_x = int((x2-x1)*0.08); pad_y = int((y2-y1)*0.12)
            x1=max(0,x1-pad_x); y1=max(0,y1-pad_y); x2=min(w,x2+pad_x); y2=min(h,y2+pad_y)
            crop=frame[y1:y2,x1:x2]
            if crop.size == 0: return ''
            # Plates are often near the lower half of the vehicle crop.
            hh=crop.shape[0]
            crop=crop[max(0,int(hh*0.35)):]
            result=self.reader.readtext(crop, detail=1, paragraph=False, allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789')
            candidates=[]
            for _, text, conf in result:
                cleaned=re.sub(r'[^A-Z0-9]','',text.upper())
                if 5 <= len(cleaned) <= 12 and conf >= 0.35:
                    candidates.append((conf,cleaned))
            candidates.sort(reverse=True)
            return candidates[0][1] if candidates else ''
        except Exception:
            return ''
