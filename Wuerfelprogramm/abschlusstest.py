"""Großer Abschlusstest: alle Testbilder durch das fertige Programm schicken.

Geprüft wird genau die Kette aus dem Livebild (live.py):
    Stufe 1  findet Würfel/Münze (modelle/stufe1.pt, Schwelle wie live: 50 %)
    Stufe 2  liest Augenzahl bzw. Kopf/Zahl aus dem Graustufen-Ausschnitt
             (modelle/stufe2.pt, mit denselben Regeln wie live, inkl. "unsicher")

Als Wahrheit (Referenz) gilt:
    Testbilder/einzel/<klasse>/  Klasse aus dem Ordner, Rahmen automatisch (finde_rahmen)
    Testbilder/wurf/...          YOLO-Labeldateien (mehrere Objekte pro Bild)

Ergebnisse (Ordner berichte/abschlusstest_<datum>/):
    matrix_gesamt.png    große Konfusionsmatrix: echte Klasse x Programm-Ergebnis,
                         mit Spalten "unsicher" und "nicht gefunden" und Zeile "Fehlalarm"
    matrix_stufe1.png    nur Rahmenerkennung (Würfel / Münze)
    matrix_stufe2.png    nur Stufe 2, auf dem echten Rahmen (ohne Fehler von Stufe 1)
    ergebnisse.csv       jedes Objekt einzeln
    zahlen.md            alle Kennzahlen als Tabellen
    fehler/              jedes falsch erkannte Objekt als Bild mit Rahmen

Aufruf:  python abschlusstest.py [--bilder ORDNER] [--schwelle 0.5] [--ausgabe ORDNER]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np

from datensaetze import (KLASSEN, STANDARD_QUELLE, Bericht, finde_rahmen, lies_bild,
                         sammle_bilder, schreib_bild, verkleinere)

ORDNER = Path(__file__).resolve().parent
MODELLE = ORDNER / "modelle"
UNSICHER, NICHT_GEFUNDEN, FEHLALARM = "unsicher", "nicht gefunden", "Fehlalarm"
KURZ = {"wuerfel_1": "1", "wuerfel_2": "2", "wuerfel_3": "3", "wuerfel_4": "4", "wuerfel_5": "5",
        "wuerfel_6": "6", "muenze_kopf": "Kopf", "muenze_zahl": "Zahl",
        UNSICHER: "unsicher", NICHT_GEFUNDEN: "nicht\ngefunden", FEHLALARM: "Fehlalarm"}


def ober(klasse: str | None) -> str | None:
    if klasse is None:
        return None
    return "Würfel" if klasse.startswith("wuerfel") else "Münze"


def xyxy(box, w, h):
    xm, ym, bw, bh = box
    return ((xm - bw / 2) * w, (ym - bh / 2) * h, (xm + bw / 2) * w, (ym + bh / 2) * h)


def iou(a, b) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    schnitt = ix * iy
    ges = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - schnitt
    return schnitt / ges if ges > 0 else 0.0


def zuordnen(echt: list, erkannt: list, mindest: float = 0.5):
    """Gierig nach größter Überlappung. Gibt {echt_index: (erkannt_index, iou)} zurück."""
    paare = sorted(((iou(e, k), i, j) for i, e in enumerate(echt) for j, k in enumerate(erkannt)),
                   reverse=True)
    belegt_e, belegt_k, ergebnis = set(), set(), {}
    for wert, i, j in paare:
        if wert < mindest:
            break
        if i in belegt_e or j in belegt_k:
            continue
        belegt_e.add(i), belegt_k.add(j)
        ergebnis[i] = (j, wert)
    return ergebnis


def zeichne_matrix(matrix: np.ndarray, zeilen: list[str], spalten: list[str], titel: str,
                   pfad: Path, diagonal: int) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    n_z, n_s = matrix.shape
    fig, ax = plt.subplots(figsize=(1.0 * n_s + 2.6, 0.8 * n_z + 2.2), dpi=150)
    summen = matrix.sum(axis=1, keepdims=True)
    anteil = np.divide(matrix, summen, out=np.zeros_like(matrix, dtype=float), where=summen > 0)
    farbe = np.zeros((n_z, n_s, 3)) + 1.0
    for i in range(n_z):
        for j in range(n_s):
            if matrix[i, j] == 0:
                continue
            richtig = i < diagonal and i == j
            basis = np.array([0.13, 0.55, 0.30]) if richtig else np.array([0.80, 0.22, 0.18])
            stark = 0.25 + 0.75 * anteil[i, j]
            farbe[i, j] = 1 - stark * (1 - basis)
    ax.imshow(farbe, aspect="auto")
    for i in range(n_z):
        for j in range(n_s):
            if matrix[i, j]:
                dunkel = anteil[i, j] > 0.55
                ax.text(j, i, str(int(matrix[i, j])), ha="center", va="center", fontsize=12,
                        fontweight="bold", color="white" if dunkel else "black")
    ax.set_xticks(range(n_s), spalten, fontsize=9)
    ax.set_yticks(range(n_z), [f"{z}  ({int(s)})" for z, s in zip(zeilen, summen[:, 0])], fontsize=9)
    ax.set_xlabel("Ergebnis des Programms", fontsize=10)
    ax.set_ylabel("echte Klasse  (Anzahl Objekte)", fontsize=10)
    ax.xaxis.set_label_position("top")
    ax.xaxis.tick_top()
    ax.set_xticks(np.arange(-0.5, n_s, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, n_z, 1), minor=True)
    ax.grid(which="minor", color="#cccccc", linewidth=0.6)
    ax.tick_params(which="minor", length=0)
    ax.set_title(titel, fontsize=11, pad=12, loc="left")
    fig.tight_layout()
    fig.savefig(pfad)
    plt.close(fig)


def prozent(a: float, b: float) -> str:
    return f"{100 * a / b:.1f} %".replace(".", ",") if b else "–"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bilder", type=Path, default=STANDARD_QUELLE, help="Ordner mit Testbilder/")
    ap.add_argument("--schwelle", type=float, default=0.5, help="Mindest-Sicherheit Stufe 1 (wie live)")
    ap.add_argument("--max-seite", type=int, default=1280, help="lange Bildseite für Stufe 1 (wie im Training)")
    ap.add_argument("--ausgabe", type=Path,
                    default=ORDNER.parent / "berichte" / f"abschlusstest_{dt.date.today():%Y-%m-%d}")
    args = ap.parse_args()

    from ultralytics import YOLO
    from live import lies_objekt

    m1, m2 = YOLO(str(MODELLE / "stufe1.pt")), YOLO(str(MODELLE / "stufe2.pt"))
    protokoll = Bericht()
    bilder = [b for b in sammle_bilder(args.bilder, protokoll) if b.art == "test"]
    if not bilder:
        print("Keine Testbilder gefunden.")
        return 1
    aus = args.ausgabe
    (aus / "fehler").mkdir(parents=True, exist_ok=True)

    spalten = KLASSEN + [UNSICHER, NICHT_GEFUNDEN]
    zeilen = KLASSEN + [FEHLALARM]
    gesamt = np.zeros((len(zeilen), len(spalten)), int)
    s1_spalten = ["Würfel", "Münze", "nicht gefunden"]
    stufe1 = np.zeros((3, 3), int)                          # Zeilen: Würfel, Münze, Fehlalarm
    stufe2 = np.zeros((len(KLASSEN), len(KLASSEN) + 1), int)  # + unsicher
    objekte_csv, ious, s1_conf = [], [], []
    quelle_zaehler: dict[str, Counter] = defaultdict(Counter)
    ohne_rahmen = []

    for bild in bilder:
        original = lies_bild(bild.pfad)
        if original is None:
            protokoll.warnung(f"nicht lesbar: {bild.pfad}")
            continue
        quelle = "einzel" if "einzel" in bild.pfad.parts else "wurf"
        if bild.auto_klasse:
            box = finde_rahmen(original)
            if box is None:
                ohne_rahmen.append(bild.pfad.name)
                protokoll.warnung(f"kein Referenzrahmen gefunden: {bild.pfad.name}")
                continue
            from datensaetze import Objekt
            bild.objekte = [Objekt(bild.auto_klasse, box)]
        klein = verkleinere(original, args.max_seite)
        h, w = klein.shape[:2]

        # Stufe 1 + Stufe 2 wie im Livebild
        erkannt = []
        for b in m1(klein, conf=args.schwelle, verbose=False)[0].boxes:
            x1, y1, x2, y2 = (float(v) for v in b.xyxy[0].tolist())
            box_norm = ((x1 + x2) / 2 / w, (y1 + y2) / 2 / h, (x2 - x1) / w, (y2 - y1) / h)
            ist_wuerfel = int(b.cls) == 0
            klasse, text, _ = lies_objekt(m2, original, box_norm, ist_wuerfel)
            erkannt.append(dict(xyxy=(x1, y1, x2, y2), wuerfel=ist_wuerfel, klasse=klasse,
                                text=text, conf=float(b.conf)))
            s1_conf.append(float(b.conf))

        echt_boxen = [xyxy(o.box, w, h) for o in bild.objekte]
        paare = zuordnen(echt_boxen, [e["xyxy"] for e in erkannt])
        benutzt = set()
        fehler_hier = []
        for i, obj in enumerate(bild.objekte):
            z = KLASSEN.index(obj.klasse)
            # Stufe 2 allein: Ausschnitt aus dem echten Rahmen
            k2, t2, _ = lies_objekt(m2, original, obj.box, obj.klasse.startswith("wuerfel"))
            stufe2[z, KLASSEN.index(k2) if k2 else len(KLASSEN)] += 1

            if i in paare:
                j, wert = paare[i]
                benutzt.add(j)
                e = erkannt[j]
                ious.append(wert)
                ergebnis = e["klasse"] or UNSICHER
                stufe1[0 if obj.klasse.startswith("wuerfel") else 1, 0 if e["wuerfel"] else 1] += 1
                conf, text = e["conf"], e["text"]
            else:
                wert, ergebnis, conf, text = 0.0, NICHT_GEFUNDEN, 0.0, ""
                stufe1[0 if obj.klasse.startswith("wuerfel") else 1, 2] += 1
            gesamt[z, spalten.index(ergebnis)] += 1
            richtig = ergebnis == obj.klasse
            quelle_zaehler[quelle]["objekte"] += 1
            quelle_zaehler[quelle]["richtig"] += richtig
            objekte_csv.append(dict(bild=bild.pfad.name, quelle=quelle, echt=obj.klasse, ergebnis=ergebnis,
                                    richtig=int(richtig), stufe2_allein=k2 or UNSICHER,
                                    iou=round(wert, 3), sicherheit_stufe1=round(conf, 3), anzeige=text))
            if not richtig:
                fehler_hier.append((echt_boxen[i], f"echt {KURZ[obj.klasse]} -> {KURZ[ergebnis]}".replace("\n", " ")))
        for j, e in enumerate(erkannt):
            if j in benutzt:
                continue
            gesamt[len(KLASSEN), spalten.index(e["klasse"] or UNSICHER)] += 1
            stufe1[2, 0 if e["wuerfel"] else 1] += 1
            objekte_csv.append(dict(bild=bild.pfad.name, quelle=quelle, echt=FEHLALARM,
                                    ergebnis=e["klasse"] or UNSICHER, richtig=0, stufe2_allein="",
                                    iou=0, sicherheit_stufe1=round(e["conf"], 3), anzeige=e["text"]))
            fehler_hier.append((e["xyxy"], f"Fehlalarm ({e['text']})"))
        quelle_zaehler[quelle]["bilder"] += 1
        bild_ok = not fehler_hier
        quelle_zaehler[quelle]["bilder_ganz_richtig"] += bild_ok

        if fehler_hier:
            ansicht = klein.copy()
            dicke = max(2, round(max(h, w) / 400))
            for o, bx in zip(bild.objekte, echt_boxen):
                cv2.rectangle(ansicht, (int(bx[0]), int(bx[1])), (int(bx[2]), int(bx[3])), (0, 200, 0), dicke)
            for bx, txt in fehler_hier:
                cv2.rectangle(ansicht, (int(bx[0]), int(bx[1])), (int(bx[2]), int(bx[3])), (0, 0, 255), dicke)
                cv2.putText(ansicht, txt, (int(bx[0]), max(15, int(bx[1]) - 6)), cv2.FONT_HERSHEY_SIMPLEX,
                            0.5 * dicke / 2, (0, 0, 255), dicke)
            schreib_bild(aus / "fehler" / f"{bild.pfad.stem}.jpg", verkleinere(ansicht, 900))

    # ---------------------------------------------------------- Ausgabe
    zeichne_matrix(gesamt, [KURZ[z].replace("\n", " ") for z in zeilen], [KURZ[s] for s in spalten],
                   "Gesamtsystem (Stufe 1 + Stufe 2), alle Testobjekte", aus / "matrix_gesamt.png", len(KLASSEN))
    zeichne_matrix(stufe1, ["Würfel", "Münze", "Fehlalarm"], ["Würfel", "Münze", "nicht\ngefunden"],
                   "Stufe 1: Rahmenerkennung (Würfel oder Münze)", aus / "matrix_stufe1.png", 2)
    zeichne_matrix(stufe2, [KURZ[k] for k in KLASSEN], [KURZ[k] for k in KLASSEN] + ["unsicher"],
                   "Stufe 2 allein (Ausschnitt aus dem echten Rahmen)", aus / "matrix_stufe2.png", len(KLASSEN))

    with open(aus / "ergebnisse.csv", "w", newline="", encoding="utf-8-sig") as f:
        schreiber = csv.DictWriter(f, fieldnames=list(objekte_csv[0]), delimiter=";")
        schreiber.writeheader()
        schreiber.writerows(objekte_csv)

    n_obj = int(gesamt[: len(KLASSEN)].sum())
    n_richtig = int(np.trace(gesamt[: len(KLASSEN), : len(KLASSEN)]))
    z = ["# Abschlusstest: Zahlen", "",
         f"Datum: {dt.datetime.now():%d.%m.%Y %H:%M}  ·  Schwelle Stufe 1: {args.schwelle:.0%}  ·  "
         f"Modelle: stufe1.pt, stufe2.pt", "",
         "## Gesamt", "",
         "| | Wert |", "|---|---|",
         f"| Testbilder | {sum(c['bilder'] for c in quelle_zaehler.values())} |",
         f"| Testobjekte | {n_obj} |",
         f"| richtig erkannt (Gesamtsystem) | {n_richtig} = **{prozent(n_richtig, n_obj)}** |",
         f"| davon unsicher | {int(gesamt[:len(KLASSEN), spalten.index(UNSICHER)].sum())} |",
         f"| nicht gefunden | {int(gesamt[:len(KLASSEN), spalten.index(NICHT_GEFUNDEN)].sum())} |",
         f"| Fehlalarme | {int(gesamt[len(KLASSEN)].sum())} |",
         f"| Stufe 2 allein richtig | {int(np.trace(stufe2[:, :len(KLASSEN)]))} = "
         f"{prozent(np.trace(stufe2[:, :len(KLASSEN)]), stufe2.sum())} |",
         f"| mittlere Überlappung (IoU) | {prozent(np.mean(ious), 1) if ious else '–'} |",
         f"| schlechteste Überlappung | {prozent(min(ious), 1) if ious else '–'} |", "",
         "## Nach Bildquelle", "", "| Quelle | Bilder | ganz richtig | Objekte | richtig |", "|---|---|---|---|---|"]
    for q, c in sorted(quelle_zaehler.items()):
        z.append(f"| {q} | {c['bilder']} | {c['bilder_ganz_richtig']} ({prozent(c['bilder_ganz_richtig'], c['bilder'])}) "
                 f"| {c['objekte']} | {c['richtig']} ({prozent(c['richtig'], c['objekte'])}) |")
    z += ["", "## Pro Klasse (Gesamtsystem)", "",
          "| Klasse | Objekte | richtig | Recall | Präzision | F1 | Stufe 2 allein |", "|---|---|---|---|---|---|---|"]
    kennzahlen = {}
    for i, k in enumerate(KLASSEN):
        tp = gesamt[i, i]
        n = gesamt[i].sum()
        vorhergesagt = gesamt[:, i].sum()
        rec = tp / n if n else 0
        pre = tp / vorhergesagt if vorhergesagt else 0
        f1 = 2 * pre * rec / (pre + rec) if pre + rec else 0
        kennzahlen[k] = dict(objekte=int(n), richtig=int(tp), recall=rec, praezision=pre, f1=f1,
                             stufe2=float(stufe2[i, i] / stufe2[i].sum()) if stufe2[i].sum() else 0)
        z.append(f"| {k} | {n} | {tp} | {prozent(rec, 1)} | {prozent(pre, 1)} | {prozent(f1, 1)} | "
                 f"{prozent(stufe2[i, i], stufe2[i].sum())} |")
    z += ["", "## Konfusionsmatrix Gesamtsystem (Zeilen = echt, Spalten = Programm)", "",
          "| echt \\ Programm | " + " | ".join(KURZ[s].replace("\n", " ") for s in spalten) + " |",
          "|---" * (len(spalten) + 1) + "|"]
    for i, zz in enumerate(zeilen):
        z.append(f"| {KURZ[zz]} | " + " | ".join(str(v) if v else "·" for v in gesamt[i]) + " |")
    if ohne_rahmen:
        z += ["", f"Ohne Referenzrahmen (nicht gewertet): {', '.join(ohne_rahmen)}"]
    if protokoll.warnungen:
        z += ["", "## Warnungen", ""] + [f"- {w}" for w in protokoll.warnungen]
    (aus / "zahlen.md").write_text("\n".join(z) + "\n", encoding="utf-8")
    (aus / "zahlen.json").write_text(json.dumps(dict(
        gesamt=gesamt.tolist(), zeilen=zeilen, spalten=spalten, stufe1=stufe1.tolist(), stufe2=stufe2.tolist(),
        quellen={q: dict(c) for q, c in quelle_zaehler.items()}, kennzahlen=kennzahlen,
        iou_mittel=float(np.mean(ious)) if ious else None, iou_min=float(min(ious)) if ious else None,
        conf_stufe1=[float(np.min(s1_conf)), float(np.mean(s1_conf))] if s1_conf else None),
        indent=1, ensure_ascii=False), encoding="utf-8")
    print("\n".join(z[:20]))
    print(f"\nFertig: {aus}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
