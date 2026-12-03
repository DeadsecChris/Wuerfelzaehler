"""Kameraquelle aus einer einfachen Eingabe machen.

    0, 1, 2 ...                 Kamera-Nummer (0 = eingebaute Laptopkamera)
    192.168.99.157              IP-Adresse aus der DroidCam-App -> http://192.168.99.157:4747/video
    192.168.99.157:4747         dasselbe mit Port
    http://...                  vollständige URL, wird unverändert benutzt (doppelte / werden repariert)
"""
from __future__ import annotations

import re
import time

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


class Kamera:
    """Liest die Kamera ununterbrochen in einem Hintergrund-Thread und hält nur das neueste Bild.

    Wichtig für Handykameras (DroidCam/IP-Stream): Werden eine Weile keine Bilder abgeholt
    (z. B. im Bestätigen-/Korrigieren-Modus mit eingefrorenem Bild), läuft der Puffer voll und
    die App trennt die Verbindung. Außerdem zeigt das Livebild so keine Verzögerung."""

    def __init__(self, quelle: int | str) -> None:
        import threading

        import cv2
        self._cap = cv2.VideoCapture(quelle)
        self._bild = None
        self._ok = self._cap.isOpened()
        self._neu = threading.Event()
        self._sperre = threading.Lock()
        self._laeuft = self._ok
        if self._ok:
            self._thread = threading.Thread(target=self._lesen, daemon=True)
            self._thread.start()
            self._neu.wait(timeout=10)       # auf das erste Bild warten

    def _lesen(self) -> None:
        fehler = 0
        while self._laeuft:
            ok, bild = self._cap.read()
            if ok:
                fehler = 0
                with self._sperre:
                    self._bild = bild
                self._neu.set()
            else:
                fehler += 1
                if fehler > 50:              # ca. 5 s lang kein Bild: Verbindung weg
                    self._ok = False
                    self._neu.set()
                    return
                time.sleep(0.1)

    def isOpened(self) -> bool:
        return self._ok and self._bild is not None

    def read(self):
        """Neuestes Bild (wartet kurz auf ein neues, damit kein Bild doppelt erkannt wird)."""
        self._neu.wait(timeout=5)
        self._neu.clear()
        with self._sperre:
            bild = None if self._bild is None else self._bild.copy()
        return (self._ok and bild is not None), bild

    def release(self) -> None:
        self._laeuft = False
        if hasattr(self, "_thread"):
            self._thread.join(timeout=2)
        self._cap.release()
