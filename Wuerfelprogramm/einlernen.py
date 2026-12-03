"""Live-Bilder einlernen: die gesammelten Bilder aus dem Testmodus ins Modell bringen.

live.py legt bestätigte/korrigierte Bilder zuerst lokal in den Live-Speicher
(Wuerfelprogramm/live_speicher/). Dort sammeln sie sich über mehrere Sessions.
Dieses Skript lernt sie in einem Rutsch ein:

    1. Datensätze erzeugen: alle Fotos aus dem Bilderordner + die neuen Live-Bilder.
       Die neuen kommen alle in train und zählen in Stufe 2 dreifach.
    2. Stufe 2 vom bisherigen Modell aus weitertrainieren (30 Epochen): die neuen
       Bilder werden gelernt, die alten laufen mit, damit nichts vergessen wird.
       Das alte Modell wird als modelle/stufe2_vorher.pt gesichert.
    3. Nur wenn das Training geklappt hat: Die Bilder wandern aus dem Live-Speicher
       in den Bilderordner (Teachbilder/wurf/live bzw. Testbilder/wurf/live)
       zu den anderen Fotos. Ab dann gehören sie zum normalen Bestand.

Gründlich alles neu trainieren geht weiter über starten.py -> "Modelle trainieren".

Aufruf:  python einlernen.py [--bilder ORDNER] [--gewicht 3]
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from datensaetze import KLASSEN, LIVE_SPEICHER, STANDARD_QUELLE

ORDNER = Path(__file__).resolve().parent


def live_bilder() -> list[Path]:
    return sorted(p for p in LIVE_SPEICHER.rglob("*.jpg")) if LIVE_SPEICHER.exists() else []


def verschiebe(bilder_ordner: Path) -> int:
    """Live-Speicher -> Bilderordner, gleicher Unterordner (Teachbilder/wurf/live ...)."""
    anzahl = 0
    for bild in live_bilder():
        rel = bild.parent.relative_to(LIVE_SPEICHER)
        ziel = bilder_ordner / rel
        ziel.mkdir(parents=True, exist_ok=True)
        klassen = ziel / "classes.txt"
        if not klassen.exists():
            klassen.write_text("\n".join(KLASSEN) + "\n", encoding="utf-8")
        for datei in (bild, bild.with_suffix(".txt")):
            if datei.exists():
                zielname = ziel / datei.name
                if zielname.exists():                       # sollte wegen Zeitstempel nie passieren
                    zielname = ziel / f"{datei.stem}_2{datei.suffix}"
                shutil.move(str(datei), str(zielname))
        anzahl += 1
    return anzahl


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bilder", type=Path, default=STANDARD_QUELLE, help="Bilderordner (OneDrive)")
    ap.add_argument("--gewicht", type=int, default=3, help="neue Bilder in Stufe 2 so oft zählen (Standard 3)")
    args = ap.parse_args()

    neue = live_bilder()
    if not neue:
        print("Der Live-Speicher ist leer, es gibt nichts einzulernen.\n"
              "Bilder kommen dort hinein über starten.py -> Live-Erkennung (B = bestätigen, K = korrigieren).")
        return 0
    if not args.bilder.is_dir():
        print(f"Bilderordner nicht gefunden: {args.bilder}. Mit --bilder angeben.")
        return 1
    teach = sum(1 for p in neue if "Testbilder" not in p.parts)
    print(f"Im Live-Speicher: {len(neue)} Bilder ({teach} Teach, {len(neue) - teach} Test).")

    print("\n=== 1/3 Datensätze erzeugen ===")
    if subprocess.call([sys.executable, "datensaetze.py", "--quelle", str(args.bilder),
                        "--live-gewicht", str(args.gewicht)], cwd=ORDNER) != 0:
        print("Datensätze konnten nicht erzeugt werden. Die Bilder bleiben im Live-Speicher.")
        return 1

    print("\n=== 2/3 Stufe 2 weitertrainieren ===")
    if subprocess.call([sys.executable, "trainieren.py", "--stufe", "2", "--weiter"], cwd=ORDNER) != 0:
        print("Training fehlgeschlagen. Die Bilder bleiben im Live-Speicher.")
        return 1

    print("\n=== 3/3 Bilder zu den anderen Fotos verschieben ===")
    n = verschiebe(args.bilder)
    print(f"{n} Bilder nach {args.bilder} verschoben. Der Live-Speicher ist wieder leer.")
    print("Falls das neue Modell schlechter ist: modelle/stufe2_vorher.pt zurück nach stufe2.pt kopieren.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
