"""Live-Erkennung mit Testmodus: Würfel und Münze erkennen, bestätigen oder korrigieren.

Ablauf je Bild:
    1. Stufe 1 (modelle/stufe1.pt) findet alle Würfel und Münzen.
    2. Jedes Objekt geht als Graustufen-Ausschnitt an Stufe 2 (modelle/stufe2.pt).
    3. Plausibilität: Ein Würfel kann nur augen_1..6 sein, eine Münze nur kopf/zahl.
    4. Münze: Zahl ab 80 %, Kopf bis 20 %, dazwischen "unsicher".
    5. Ergebnis: Kopf = Summe der Augen, Zahl = Produkt.

Formfilter: Ein Objekt wird erst angezeigt und mitgezählt, wenn Stufe 1 es in
FORM_MINDEST der letzten FORM_BILDER Kamerabilder an derselben Stelle als dieselbe
Form (Würfel bzw. Münze) gefunden hat. Kurz aufflackernde Rahmen (Fehlalarme,
unbekannte Formen am Bildrand) werden so ignoriert: kein Rahmen, kein Ergebnis,
nicht im Testmodus. Einmal bestätigt bleibt die Form bestätigt, solange das Objekt
im Bild ist (auch wenn der Würfel noch rollt). Taste U blendet die unbestätigten
Rahmen zur Kontrolle grau ein.

Festhalten: Jedes Objekt wird über mehrere Kamerabilder verfolgt. Ist seine Klasse
FEST_BILDER Bilder lang (mindestens FEST_ANTEIL davon) gleich, wird sie festgehalten
(grün, "fest") und flackert nicht mehr. Wird das Objekt bewegt, beginnt es von vorn.
Das Ergebnis oben erscheint erst, wenn alle Objekte fest sind.

Testmodus "Würfelbild prüfen" (Prinzip wie beim Schere-Stein-Papier-Projekt):
    Bestätigen (Taste B)   Bild wird eingefroren: "Stimmt das ganze Würfelbild?"
                           J = alles richtig, speichern. N = einzeln durchgehen.
    Durchgehen (Taste K)   Bild wird eingefroren, die Objekte werden der Reihe nach
                           markiert. Je Objekt: J/Enter = richtig (weiter), oder erst
                           1-6 / K = Kopf / Z = Zahl wählen (überschreibbar) und dann J.
                           Nach dem letzten Objekt wird gespeichert. Backspace = zurück,
                           Klick = Objekt direkt wählen. Hat Stufe 1 Würfel und Münze
                           verwechselt, stellt die Klasse auch die Oberklasse um.
    Rahmen falsch (R)      beim Durchgehen: Bild kommt zum Nachlabeln in Label Studio.
    Teach/Test (T)         gespeicherte Bilder gehen nach Teachbilder (Standard) oder Testbilder.

Bestätigte/korrigierte Bilder kommen zuerst in den lokalen Live-Speicher:
    live_speicher/Teachbilder/wurf/live/live_<Zeit>.jpg + .txt   Bild mit YOLO-Label (8 Klassen)
Dort sammeln sie sich über mehrere Sessions, bis sie eingelernt werden
(starten.py -> "Live-Bilder einlernen" oder beim Beenden). Danach wandern sie in den
Bilderordner (OneDrive) zu den anderen Fotos. Direkt im Bilderordner landen:
    nachlabeln/live_<Zeit>.jpg                      Bilder mit falschen/fehlenden Rahmen
    live_protokoll.csv                              jede Bewertung (richtig/falsch)

Tasten im Livebild: B = bestätigen, K = durchgehen, T, U = unbestätigte Rahmen zeigen,
+ / - (Schwelle Stufe 1), Q = Beenden.

Aufruf:  python live.py [--kamera 0|URL] [--schwelle 0.5] [--bilder ORDNER]
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter, deque
import math
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from datensaetze import KLASSEN, LIVE_SPEICHER, STANDARD_QUELLE, ausschnitt
from kamera import Kamera, kamera_quelle

ORDNER = Path(__file__).resolve().parent
MODELLE = ORDNER / "modelle"
GRUEN, GELB, ROT, WEISS, GRAU, BLAU = (0, 200, 0), (0, 220, 255), (0, 0, 255), (255, 255, 255), (90, 90, 90), (255, 160, 0)
FEST_BILDER = 8                                # so viele Kamerabilder ...
FEST_ANTEIL = 0.8                              # ... davon mind. 80 % gleich -> Klasse festhalten
FORM_BILDER = 5                                # Formfilter: in den letzten 5 Kamerabildern ...
FORM_MINDEST = 4                               # ... mind. 4-mal dieselbe Form -> Objekt zählt
LEISTE = 56                                    # Höhe der Button-Leiste unter dem Bild
KLASSEN_TASTEN = {"1": "wuerfel_1", "2": "wuerfel_2", "3": "wuerfel_3", "4": "wuerfel_4",
                  "5": "wuerfel_5", "6": "wuerfel_6", "k": "muenze_kopf", "z": "muenze_zahl"}
KURZ = {"wuerfel_1": "1", "wuerfel_2": "2", "wuerfel_3": "3", "wuerfel_4": "4", "wuerfel_5": "5",
        "wuerfel_6": "6", "muenze_kopf": "Kopf", "muenze_zahl": "Zahl", None: "?"}


# ---------------------------------------------------------------- Erkennung
def lade_modelle():
    from ultralytics import YOLO
    fehlt = [p.name for p in (MODELLE / "stufe1.pt", MODELLE / "stufe2.pt") if not p.exists()]
    if fehlt:
        print(f"Modell fehlt: {', '.join(fehlt)}. Zuerst trainieren (starten.py -> Trainieren).")
        return None, None
    return YOLO(str(MODELLE / "stufe1.pt")), YOLO(str(MODELLE / "stufe2.pt"))


def lies_objekt(m2, bild: np.ndarray, box_norm, ist_wuerfel: bool):
    """Gibt (Klasse, Text, Farbe) zurück. Klasse: 'wuerfel_1'..'muenze_zahl' oder None."""
    teil = ausschnitt(bild, box_norm, 0.1)
    if teil is None:
        return None, "?", ROT
    erg = m2(cv2.cvtColor(teil, cv2.COLOR_GRAY2BGR), verbose=False)[0]
    p = {erg.names[i]: float(w) for i, w in enumerate(erg.probs.data.tolist())}
    if ist_wuerfel:
        augen = {k: v for k, v in p.items() if k.startswith("augen_")}
        if not augen:
            return None, "?", ROT
        beste = max(augen, key=augen.get)
        sicher = augen[beste] / max(sum(augen.values()), 1e-9)
        return f"wuerfel_{beste[-1]}", f"{beste[-1]} ({sicher:.0%})", GRUEN if sicher >= 0.6 else GELB
    kopf, zahl = p.get("kopf", 0.0), p.get("zahl", 0.0)
    anteil_zahl = zahl / max(kopf + zahl, 1e-9)
    if anteil_zahl >= 0.8:
        return "muenze_zahl", f"Zahl ({anteil_zahl:.0%})", GRUEN
    if anteil_zahl <= 0.2:
        return "muenze_kopf", f"Kopf ({1 - anteil_zahl:.0%})", GRUEN
    return None, f"unsicher ({anteil_zahl:.0%} Zahl)", GELB


def erkenne(m1, m2, bild: np.ndarray, schwelle: float) -> list[dict]:
    h, w = bild.shape[:2]
    objekte = []
    for box in m1(bild, conf=schwelle, verbose=False)[0].boxes:
        x1, y1, x2, y2 = (int(v) for v in box.xyxy[0].tolist())
        ist_wuerfel = int(box.cls) == 0
        box_norm = ((x1 + x2) / 2 / w, (y1 + y2) / 2 / h, (x2 - x1) / w, (y2 - y1) / h)
        klasse, text_, farbe = lies_objekt(m2, bild, box_norm, ist_wuerfel)
        objekte.append(dict(xyxy=(x1, y1, x2, y2), box=box_norm, wuerfel=ist_wuerfel, klasse=klasse,
                            erkannt=klasse, text=text_, farbe=farbe, conf=float(box.conf)))
    objekte.sort(key=lambda o: (o["xyxy"][0], o["xyxy"][1]))   # von links nach rechts nummerieren
    return objekte


def _iou(a, b) -> float:
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    schnitt = ix * iy
    flaeche = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - schnitt
    return schnitt / flaeche if flaeche > 0 else 0.0


def _verschoben(alt, neu) -> bool:
    """Mitte um mehr als 30 % der Objektgröße gewandert -> neu gewürfelt/bewegt."""
    groesse = max(alt[2] - alt[0], alt[3] - alt[1], 1)
    dx = (alt[0] + alt[2] - neu[0] - neu[2]) / 2
    dy = (alt[1] + alt[3] - neu[1] - neu[3]) / 2
    return math.hypot(dx, dy) > 0.3 * groesse


def _abstand(a, b) -> float:
    """Abstand der Mitten, gemessen in Objektgrößen."""
    groesse = max(a[2] - a[0], a[3] - a[1], b[2] - b[0], b[3] - b[1], 1)
    return math.hypot((a[0] + a[2] - b[0] - b[2]) / 2, (a[1] + a[3] - b[1] - b[3]) / 2) / groesse


class Verfolger:
    """Verfolgt die Objekte über mehrere Kamerabilder und hält sichere Klassen fest."""

    def __init__(self) -> None:
        self.spuren: list[dict] = []

    def aktualisiere(self, objekte: list[dict]) -> list[dict]:
        """Gibt nur die Objekte zurück, deren Form bestätigt ist (Formfilter)."""
        for s in self.spuren:
            s["gefunden"] = False
        for o in sorted(objekte, key=lambda o: -o["conf"]):
            kandidaten = [(_iou(o["xyxy"], s["xyxy"]), s) for s in self.spuren if not s["gefunden"]]
            wert, spur = max(kandidaten, key=lambda k: k[0], default=(0.0, None))
            if spur is None or wert < 0.3:
                # schnell bewegt (rollt): nächste Spur, deren Mitte höchstens eine Objektgröße entfernt ist
                nah = [(_abstand(o["xyxy"], s["xyxy"]), s) for s in self.spuren if not s["gefunden"]]
                d, s_nah = min(nah, key=lambda k: k[0], default=(math.inf, None))
                if s_nah is not None and d <= 1.0:
                    wert, spur = 1.0, s_nah
            if spur is None or wert < 0.3:
                spur = dict(verlauf=deque(maxlen=FEST_BILDER), fest=None,
                            formen=deque(maxlen=FORM_BILDER), form_ok=False)
                self.spuren.append(spur)
            elif _verschoben(spur["xyxy"], o["xyxy"]):
                spur["verlauf"].clear()
                spur["fest"] = None
            spur.update(xyxy=o["xyxy"], gefunden=True, weg=0)
            spur["verlauf"].append((o["wuerfel"], o["klasse"]))
            spur["formen"].append(o["wuerfel"])
            if not spur["form_ok"]:
                form, anzahl = Counter(f for f in spur["formen"] if f is not None).most_common(1)[0]
                spur["form_ok"] = anzahl >= FORM_MINDEST
            o["bestaetigt"] = spur["form_ok"]
            if len(spur["verlauf"]) == FEST_BILDER:
                (wuerfel, klasse), anzahl = Counter(spur["verlauf"]).most_common(1)[0]
                if klasse is not None and anzahl >= FEST_ANTEIL * FEST_BILDER:
                    spur["fest"] = (wuerfel, klasse)       # auch Umstellen, wenn es lange anders aussieht
            if spur["fest"]:
                o["wuerfel"], o["klasse"] = spur["fest"]
                o["erkannt"] = o["klasse"]
                o["text"], o["farbe"], o["fest"] = f"{KURZ[o['klasse']]} fest", GRUEN, True
            else:
                o["fest"] = False
                o["fortschritt"] = len(spur["verlauf"]) / FEST_BILDER
        for s in self.spuren:
            if not s["gefunden"]:
                s["weg"] += 1
                s["formen"].append(None)               # in diesem Bild nicht gesehen
        self.spuren = [s for s in self.spuren if s["weg"] <= 5]   # ca. 5 Bilder verschwunden -> vergessen
        return [o for o in objekte if o["bestaetigt"]]


def ergebnis_text(objekte: list[dict]) -> str:
    augen = [int(o["klasse"][-1]) for o in objekte if o["wuerfel"] and o["klasse"]]
    muenze = [o["klasse"] for o in objekte if not o["wuerfel"]]
    if not augen:
        if len(muenze) == 1:                 # nur Münze im Bild (z. B. zum Üben/Korrigieren)
            return f"Muenze: {KURZ[muenze[0]] if muenze[0] else 'unsicher'}  (keine Wuerfel)"
        return "Keine Wuerfel erkannt"
    if len(muenze) != 1:
        return f"Augen: {' '.join(map(str, augen))}  |  Muenze: {'keine' if not muenze else 'mehrere'}"
    if muenze[0] == "muenze_kopf":
        return f"KOPF: {' + '.join(map(str, augen))} = {sum(augen)}"
    if muenze[0] == "muenze_zahl":
        return f"ZAHL: {' x '.join(map(str, augen))} = {math.prod(augen)}"
    return f"Augen: {' '.join(map(str, augen))}  |  Muenze unsicher"


# ---------------------------------------------------------------- Speichern
def zeitstempel() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]


def schreib_jpg(pfad: Path, bild: np.ndarray) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    ok, daten = cv2.imencode(".jpg", bild, [cv2.IMWRITE_JPEG_QUALITY, 95])
    if not ok:
        raise RuntimeError(f"Speichern fehlgeschlagen: {pfad}")
    daten.tofile(str(pfad))


def speichere_gelabelt(bilder: Path, ziel: str, bild: np.ndarray, objekte: list[dict]) -> Path:
    """bilder = Wurzel mit Teachbilder/ und Testbilder/ (hier: der lokale Live-Speicher)."""
    ordner = bilder / ("Teachbilder" if ziel == "teach" else "Testbilder") / "wurf" / "live"
    ordner.mkdir(parents=True, exist_ok=True)
    klassen_datei = ordner / "classes.txt"      # legt die Reihenfolge der Klassen-Nummern fest
    if not klassen_datei.exists():
        klassen_datei.write_text("\n".join(KLASSEN) + "\n", encoding="utf-8")
    name = f"live_{zeitstempel()}"
    schreib_jpg(ordner / f"{name}.jpg", bild)
    (ordner / f"{name}.txt").write_text("".join(
        f"{KLASSEN.index(o['klasse'])} {o['box'][0]:.6f} {o['box'][1]:.6f} {o['box'][2]:.6f} {o['box'][3]:.6f}\n"
        for o in objekte), encoding="utf-8")
    return ordner / f"{name}.jpg"


def protokolliere(bilder: Path, ziel: str, aktion: str, objekte: list[dict], datei: str,
                  alles_richtig: bool | None = None) -> None:
    pfad = bilder / "live_protokoll.csv"
    neu = not pfad.exists()
    with open(pfad, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        if neu:
            w.writerow(["zeit", "ziel", "aktion", "objekte", "erkannt", "richtig", "alles_richtig", "datei"])
        erkannt = [KURZ[o["erkannt"]] for o in objekte]
        richtig = [KURZ[o["klasse"]] for o in objekte]
        if alles_richtig is None:
            alles_richtig = erkannt == richtig
        w.writerow([datetime.now().isoformat(timespec="seconds"), ziel, aktion, len(objekte),
                    " ".join(erkannt), " ".join(richtig), "ja" if alles_richtig else "nein", datei])


# ---------------------------------------------------------------- Anzeige
def text(bild, t, pos, farbe=WEISS, skala=0.6):
    cv2.putText(bild, t, pos, cv2.FONT_HERSHEY_SIMPLEX, skala, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(bild, t, pos, cv2.FONT_HERSHEY_SIMPLEX, skala, farbe, 1 if skala < 0.8 else 2, cv2.LINE_AA)


def zeichne_unbestaetigte(anzeige, objekte):
    """Nur zur Kontrolle (Taste U): Rahmen, die der Formfilter (noch) ignoriert."""
    for o in objekte:
        x1, y1, x2, y2 = o["xyxy"]
        cv2.rectangle(anzeige, (x1, y1), (x2, y2), GRAU, 1)
        text(anzeige, f"ignoriert {o['conf']:.0%}", (x1, max(14, y1 - 4)), GRAU, 0.45)


def zeichne_objekte(anzeige, objekte, nummern=False, auswahl=-1):
    for i, o in enumerate(objekte):
        x1, y1, x2, y2 = o["xyxy"]
        farbe = BLAU if i == auswahl else (GRUEN if o.get("geprueft") else o["farbe"])
        cv2.rectangle(anzeige, (x1, y1), (x2, y2), farbe, 4 if i == auswahl else 2)
        name = "Wuerfel" if o["wuerfel"] else "Muenze"
        if not nummern and not o.get("fest") and "fortschritt" in o:     # Balken bis zum Festhalten
            cv2.rectangle(anzeige, (x1, y2 + 4), (x1 + int((x2 - x1) * o["fortschritt"]), y2 + 9), farbe, -1)
        if nummern:
            geaendert = " (korr.)" if o["klasse"] != o["erkannt"] else ""
            ok = " OK" if o.get("geprueft") else ""
            beschriftung = f"{i + 1}: {name} {KURZ[o['klasse']]}{geaendert}{ok}"
        else:
            beschriftung = f"{name} {o['conf']:.0%}: {o['text']}"
        (tw, _), _ = cv2.getTextSize(beschriftung, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
        text(anzeige, beschriftung, (max(0, min(x1, anzeige.shape[1] - tw - 4)), max(18, y1 - 6)), farbe)


def baue_leiste(breite: int, zeilen: list[list[tuple[str, str]]], aktiv: str | None = None) -> tuple[np.ndarray, list]:
    """Zeichnet eine oder mehrere Zeilen Buttons; gibt Bild und Liste (x1, y1, x2, y2, aktion) zurück.
    Der Button mit der Aktion `aktiv` wird grün hervorgehoben (gewählte Klasse)."""
    leiste = np.full((LEISTE * 2, breite, 3), 40, np.uint8)     # immer 2 Zeilen hoch, damit das Fenster nicht springt
    rand, abstand = 6, 6
    bereiche = []
    for z, knoepfe in enumerate(zeilen):
        bw = (breite - 2 * rand - abstand * (len(knoepfe) - 1)) // max(1, len(knoepfe))
        y1, y2 = z * LEISTE + 8, (z + 1) * LEISTE - 8
        for i, (beschriftung, aktion) in enumerate(knoepfe):
            x1 = rand + i * (bw + abstand)
            x2 = x1 + bw
            an = aktiv is not None and aktion.lower() == aktiv
            cv2.rectangle(leiste, (x1, y1), (x2, y2), (0, 150, 0) if an else (80, 80, 80), -1)
            cv2.rectangle(leiste, (x1, y1), (x2, y2), WEISS if an else (160, 160, 160), 2 if an else 1)
            skala = 0.5
            (tw, th), _ = cv2.getTextSize(beschriftung, cv2.FONT_HERSHEY_SIMPLEX, skala, 1)
            if tw > bw - 4:
                skala = 0.5 * (bw - 4) / tw
                (tw, th), _ = cv2.getTextSize(beschriftung, cv2.FONT_HERSHEY_SIMPLEX, skala, 1)
            cv2.putText(leiste, beschriftung, (x1 + max(2, (bw - tw) // 2), (y1 + y2) // 2 + th // 2),
                        cv2.FONT_HERSHEY_SIMPLEX, skala, WEISS, 1, cv2.LINE_AA)
            bereiche.append((x1, z * LEISTE, x2, (z + 1) * LEISTE, aktion))
    return leiste, bereiche


# ---------------------------------------------------------------- Hauptprogramm
def nachtrainieren(bilder: Path) -> None:
    subprocess.call([sys.executable, "einlernen.py", "--bilder", str(bilder)], cwd=ORDNER)


def main() -> int:
    ap = argparse.ArgumentParser(description="Live-Erkennung mit Testmodus")
    ap.add_argument("--kamera", default="0", help="Kamera-Nummer, IP der DroidCam-App oder URL")
    ap.add_argument("--schwelle", type=float, default=0.5, help="Mindest-Sicherheit Stufe 1 (Standard 0.5)")
    ap.add_argument("--bilder", type=Path, default=STANDARD_QUELLE, help="Bilderordner (OneDrive)")
    args = ap.parse_args()

    m1, m2 = lade_modelle()
    if m1 is None:
        return 1
    if not args.bilder.is_dir():
        print(f"Bilderordner nicht gefunden: {args.bilder} (Testmodus speichert dorthin). Mit --bilder angeben.")
        return 1
    quelle = kamera_quelle(args.kamera)
    kamera = Kamera(quelle)
    if not kamera.isOpened():
        print(f"Kamera {args.kamera} lässt sich nicht öffnen. Andere Nummer oder URL probieren.")
        return 1

    fenster = "Wuerfel-Zaehler live"
    cv2.namedWindow(fenster, cv2.WINDOW_NORMAL)
    klick = {"pos": None}
    cv2.setMouseCallback(fenster, lambda ev, x, y, *_: klick.update(pos=(x, y)) if ev == cv2.EVENT_LBUTTONDOWN else None)

    schwelle, ziel = args.schwelle, "teach"
    modus = "live"                 # live | bestaetigen | pruefen
    verfolger = Verfolger()
    eingefroren, objekte, auswahl = None, [], 0
    zeige_unbestaetigt = False
    bewertet = richtig_gezaehlt = gespeichert = 0
    meldung, meldung_bis = "", 0.0
    fps, letzte = 0.0, time.time()

    def melde(t: str) -> None:
        nonlocal meldung, meldung_bis
        meldung, meldung_bis = t, time.time() + 3
        print(t)

    def speichern(aktion: str) -> None:
        nonlocal gespeichert, bewertet, richtig_gezaehlt
        pfad = speichere_gelabelt(LIVE_SPEICHER, ziel, eingefroren, objekte)
        alles_richtig = all(o["klasse"] == o["erkannt"] for o in objekte)
        protokolliere(args.bilder, ziel, aktion, objekte, pfad.name)
        gespeichert += 1
        bewertet += 1
        richtig_gezaehlt += alles_richtig
        melde(f"Im Live-Speicher ({'Teach' if ziel == 'teach' else 'Test'}): {pfad.name}")

    while True:
        if modus == "live":
            ok, bild = kamera.read()
            if not ok:
                print("Kein Bild von der Kamera.")
                break
            alle = erkenne(m1, m2, bild, schwelle)
            objekte = verfolger.aktualisiere(alle)          # nur Objekte mit bestätigter Form
            anzeige = bild.copy()
            if zeige_unbestaetigt:
                zeichne_unbestaetigte(anzeige, [o for o in alle if not o["bestaetigt"]])
            zeichne_objekte(anzeige, objekte)
            jetzt = time.time()
            fps = 0.9 * fps + 0.1 / max(jetzt - letzte, 1e-6)
            letzte = jetzt
            n_fest = sum(o["fest"] for o in objekte)
            if alle and not objekte:
                kopf1 = "Pruefe Form ..."
            elif objekte and n_fest < len(objekte):
                kopf1 = f"Ruhig halten ... {n_fest} von {len(objekte)} Objekten fest"
            else:
                kopf1 = ergebnis_text(objekte)
            quote = f"  |  Testmodus: {richtig_gezaehlt}/{bewertet} richtig" if bewertet else ""
            ignoriert = f"  |  ignoriert: {len(alle) - len(objekte)}" if zeige_unbestaetigt else ""
            kopf2 = (f"{fps:.0f} FPS  |  Schwelle {schwelle:.0%}  |  Ziel: {'TEACH' if ziel == 'teach' else 'TEST'}"
                     f"{quote}{ignoriert}")
            knoepfe = [[("Bestaetigen (B)", "b"), ("Durchgehen (K)", "k"),
                        (f"Ziel: {'Teach' if ziel == 'teach' else 'Test'} (T)", "t"),
                        (f"Ignorierte {'aus' if zeige_unbestaetigt else 'an'} (U)", "u"), ("Beenden (Q)", "q")]]
        else:
            anzeige = eingefroren.copy()
            zeichne_objekte(anzeige, objekte, nummern=True, auswahl=auswahl if modus == "pruefen" else -1)
            if modus == "bestaetigen":
                kopf1 = "Stimmt das ganze Wuerfelbild?  " + ergebnis_text(objekte)
                kopf2 = "J = ja, alles richtig, speichern   |   N = nein, einzeln durchgehen   |   Esc = abbrechen"
                knoepfe = [[("Ja, alles richtig (J)", "j"), ("Einzeln durchgehen (N)", "n"), ("Abbrechen (Esc)", "esc")]]
            else:
                o = objekte[auswahl]
                art = "Wuerfel" if o["wuerfel"] else "Muenze"
                nr = f"Objekt {auswahl + 1}/{len(objekte)} ({art})"
                if o["klasse"] != o["erkannt"]:
                    kopf1 = f"{nr}: {KURZ[o['erkannt']]} -> {KURZ[o['klasse']]}  (J = weiter)"
                else:
                    kopf1 = f"{nr}: erkannt {KURZ[o['erkannt']]}. Richtig?"
                aktiv = next((k for k, v in KLASSEN_TASTEN.items() if v == o["klasse"]), None)
                kopf2 = "J = richtig  |  1-6/K/Z = korrigieren  |  Backspace = zurueck  |  R = Rahmen falsch"
                knoepfe = [[("1", "1"), ("2", "2"), ("3", "3"), ("4", "4"), ("5", "5"), ("6", "6"),
                            ("Kopf", "K"), ("Zahl", "Z")],
                           [("Richtig, weiter (J)", "j"), ("Zurueck", "zurueck"),
                            ("Rahmen falsch (R)", "r"), ("Abbrechen (Esc)", "esc")]]

        h, w = anzeige.shape[:2]
        cv2.rectangle(anzeige, (0, 0), (w, 64), (0, 0, 0), -1)
        text(anzeige, kopf1, (10, 28), WEISS, 0.8)
        text(anzeige, kopf2, (10, 54), (200, 200, 200), 0.5)
        if meldung and time.time() < meldung_bis:
            text(anzeige, meldung, (10, h - 12), GELB, 0.6)
        leiste, bereiche = baue_leiste(w, knoepfe, aktiv if modus == "pruefen" else None)
        cv2.imshow(fenster, np.vstack([anzeige, leiste]))

        # Eingabe: Taste oder Klick
        roh = cv2.waitKey(1 if modus == "live" else 30)
        aktion = None
        if roh != -1:
            taste = roh & 0xFF
            aktion = {13: "enter", 10: "enter", 27: "esc", 9: "tab", 8: "zurueck"}.get(taste, chr(taste).lower())
        elif klick["pos"]:
            x, y = klick["pos"]
            klick["pos"] = None
            if y >= h:
                aktion = next((a for x1, y1, x2, y2, a in bereiche if x1 <= x <= x2 and y1 <= y - h < y2), None)
                aktion = aktion.lower() if aktion else None
            elif modus == "pruefen":
                for i, o in enumerate(objekte):
                    x1, y1, x2, y2 = o["xyxy"]
                    if x1 <= x <= x2 and y1 <= y <= y2:
                        auswahl = i
        elif cv2.getWindowProperty(fenster, cv2.WND_PROP_VISIBLE) < 1:
            break
        if aktion is None:
            continue

        if modus == "live":
            if aktion == "q":
                break
            if aktion in ("b", "k"):
                if not objekte:
                    melde("Nichts erkannt, nichts zu bewerten.")
                    continue
                eingefroren, auswahl = bild.copy(), 0
                for o in objekte:
                    o["geprueft"] = False
                if aktion == "b" and any(o["klasse"] is None for o in objekte):
                    melde("Mindestens ein Objekt ist unsicher (?). Bitte einzeln durchgehen.")
                    modus = "pruefen"
                else:
                    modus = "bestaetigen" if aktion == "b" else "pruefen"
            elif aktion == "t":
                ziel = "test" if ziel == "teach" else "teach"
                melde(f"Gespeicherte Bilder gehen jetzt nach {'Testbilder' if ziel == 'test' else 'Teachbilder'}.")
            elif aktion == "u":
                zeige_unbestaetigt = not zeige_unbestaetigt
                melde("Unbestaetigte Rahmen werden " + ("grau angezeigt." if zeige_unbestaetigt else "ausgeblendet."))
            elif aktion in ("+", "="):
                schwelle = min(0.95, schwelle + 0.05)
            elif aktion == "-":
                schwelle = max(0.05, schwelle - 0.05)

        elif modus == "bestaetigen":
            if aktion == "j":
                speichern("bestaetigt")
                modus = "live"
            elif aktion in ("n", "k"):
                auswahl, modus = 0, "pruefen"
            elif aktion == "esc":
                modus = "live"

        elif modus == "pruefen":
            if aktion == "tab":
                auswahl = (auswahl + 1) % len(objekte)
            elif aktion == "zurueck":
                auswahl = max(0, auswahl - 1)
                objekte[auswahl]["geprueft"] = False
            elif aktion in KLASSEN_TASTEN:
                neu = KLASSEN_TASTEN[aktion]
                o = objekte[auswahl]
                if o["wuerfel"] != neu.startswith("wuerfel"):
                    # Stufe 1 hat Würfel und Münze verwechselt: Rahmen passt, nur die Oberklasse
                    # stimmt nicht. Das Label (8 Klassen) legt beide Stufen fest, also einfach umstellen.
                    o["wuerfel"] = neu.startswith("wuerfel")
                    melde(f"Objekt {auswahl + 1} ist jetzt " + ("Wuerfel" if o["wuerfel"] else "Muenze") + ".")
                o["klasse"] = neu        # erneut drücken überschreibt; weiter mit J/Enter
            elif aktion in ("j", "enter"):
                o = objekte[auswahl]
                if o["klasse"] is None:
                    melde(f"Objekt {auswahl + 1} ist unsicher: bitte erst die richtige Klasse waehlen.")
                    continue
                o["geprueft"] = True
                offen = [i for i, o in enumerate(objekte) if not o["geprueft"]]
                if offen:
                    auswahl = next((i for i in offen if i > auswahl), offen[0])
                else:
                    geaendert = any(o["klasse"] != o["erkannt"] for o in objekte)
                    speichern("korrigiert" if geaendert else "bestaetigt")
                    modus = "live"
            elif aktion == "r":
                pfad = args.bilder / "nachlabeln" / f"live_{zeitstempel()}.jpg"
                schreib_jpg(pfad, eingefroren)
                protokolliere(args.bilder, ziel, "rahmen_falsch", objekte, pfad.name, alles_richtig=False)
                bewertet += 1
                melde(f"Zum Nachlabeln gespeichert: nachlabeln/{pfad.name}")
                modus = "live"
            elif aktion == "esc":
                for o in objekte:
                    o["klasse"] = o["erkannt"]
                modus = "live"

    kamera.release()
    cv2.destroyAllWindows()
    if bewertet:
        print(f"\nTestmodus: {richtig_gezaehlt} von {bewertet} Bewertungen ganz richtig "
              f"({100 * richtig_gezaehlt / bewertet:.0f} %). Protokoll: {args.bilder / 'live_protokoll.csv'}")
    if gespeichert:
        print(f"{gespeichert} Bilder in den Live-Speicher gelegt (insgesamt noch nicht eingelernt: "
              f"{sum(1 for _ in LIVE_SPEICHER.rglob('live_*.jpg'))}).")
        try:
            antwort = input("Jetzt einlernen? Sonst bleiben sie im Speicher, bis du in starten.py "
                            "'Live-Bilder einlernen' wählst. [j/N]: ").strip().lower()
        except EOFError:
            antwort = ""
        if antwort == "j":
            nachtrainieren(args.bilder)
        else:
            print("Später: starten.py -> 8 (Gesammelte Live-Bilder einlernen).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
