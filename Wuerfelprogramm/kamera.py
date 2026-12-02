"""Kameraquelle aus einer einfachen Eingabe machen.

    0, 1, 2 ...                 Kamera-Nummer (0 = eingebaute Laptopkamera)
    192.168.99.157              IP-Adresse aus der DroidCam-App -> http://192.168.99.157:4747/video
    192.168.99.157:4747         dasselbe mit Port
    http://...                  vollständige URL, wird unverändert benutzt (doppelte / werden repariert)
"""
from __future__ import annotations

import re

DROIDCAM_PORT = 4747


def kamera_quelle(eingabe: str) -> int | str:
    text = eingabe.strip()
    if text.isdigit():
        return int(text)
    m = re.fullmatch(r"(\d{1,3}(?:\.\d{1,3}){3})(?::(\d+))?/?", text)
    if m:
        return f"http://{m.group(1)}:{m.group(2) or DROIDCAM_PORT}/video"
    if "://" in text:
        schema, rest = text.split("://", 1)
        return f"{schema}://{re.sub(r'/{2,}', '/', rest)}"
    return text
