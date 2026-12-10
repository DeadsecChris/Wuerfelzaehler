# Würfel-Zähler: Ergebnis und Entwicklung

Team Christian Maschke und Niklas Bäricke · Stand 09.12.2026

## 1. Ergebnis: alter Stand und jetzt

| | Alter Stand (Probelauf 25.11.) | Jetzt (Abschlusstest 09.12.) |
|---|---|---|
| Testobjekte | 16 (2 pro Klasse) | **92** (20 % der Gesamtmenge pro Klasse) |
| **Gesamtsystem richtig** | 75 % (12 von 16) | **92,4 %** (85 von 92) |
| Würfel-Augenzahl | 67 % | **93,0 %** |
| Münze Kopf/Zahl | 100 % (4 Objekte) | 90,5 % (21 Objekte) |
| Würfel/Münze gefunden (Stufe 1) | 100 % | 100 % |
| Fehlalarme | 0 | 2 (am Bildrand) |
| Stufe 2 allein (Augenzahl lesen) | 56 % | **96,7 %** |

### Alter Stand: 25.11.2026

![Konfusionsmatrix alter Stand](matrix_alt_2026-11-25.png)

### Jetzt: 09.12.2026

![Konfusionsmatrix jetzt](matrix_gesamt.png)

Zeile = echte Klasse, Spalte = Antwort des Programms. Grün = richtig, rot = falsch.

- Früher waren vor allem 5 und 6 vertauscht. Jetzt gibt es nur noch einzelne Fehler direkt neben der Diagonale (2→4, 3→4, 5↔6, Kopf→Zahl).
- Würfel und Münze werden nie verwechselt, und kein Objekt wird übersehen.
- 4 der 7 Fehler kommen von einem etwas zu großen Rahmen, die anderen 3 von schräg fotografierten oder sehr kleinen Würfeln.
- Das Ziel aus dem Lastenheft war mindestens 90 %. Mit 92,4 % ist es erreicht.

## 2. Unsere Entwicklungsschritte

**1. Rahmenerkennung (Stufe 1)**
- YOLO11n findet Würfel und Münzen im Farbbild. Es gibt nur 2 Klassen: Würfel und Münze.
- Transfer Learning: Das Training startet vom vortrainierten Modell.
- Die Bilder werden beim Training verändert (Farbton, Helligkeit, Drehung), damit die KI nicht nach der Farbe geht.
- Einzelfotos werden nicht gelabelt: Die Klasse kommt aus dem Ordner, den Rahmen sucht das Programm automatisch über den Kontrast.
- Das Finden war schon im ersten Probelauf gelöst (100 %).

**2. Klassenbestimmung (Stufe 2)**
- YOLO11n-cls liest die Augenzahl bzw. Kopf/Zahl aus dem ausgeschnittenen Objekt, in Graustufen mit 96 × 96 Pixeln.
- Plausibilitätsprüfung: Ein Würfel kann nur 1 bis 6 sein, eine Münze nur Kopf oder Zahl.
- Die Münze hat drei mögliche Antworten: Kopf, Zahl oder „unsicher“.
- Im Probelauf lag Stufe 2 nur bei 56 %. Mit 3 gedrehten Kopien pro Ausschnitt und längerem Training stieg sie auf 81 %.

**3. Aktives Teachen im Testmodus**
- Im Livebild (Handy über DroidCam) bestätigt oder korrigiert ein Mensch die Antwort der KI.
- Das Bild wird mit fertigem Label gespeichert, von Hand labeln ist also nicht nötig.
- So kamen bis zum 04.12. 79 Live-Würfe aus dem echten Spielaufbau dazu.
- Eine Klasse wird erst festgehalten, wenn sie mehrere Bilder lang gleich bleibt. Dadurch flackert nichts.

**4. Nachtrainieren mit Ergebnisberichten**
- Die gesammelten Live-Bilder werden schnell eingelernt: Stufe 2 trainiert vom alten Modell aus weiter.
- Das volle Training läuft auf dem Gaming-PC mit Grafikkarte und dauert dort Minuten statt Stunden.
- Nach jeder Runde gibt es einen Ergebnisbericht mit Testbildern, die die KI nie gesehen hat.

**5. Abschlusstest und Formfilter**
- Der große Test mit 20 % Testbildern (92 Objekte) ergab 92,4 % richtig. Mit `starten.py` → 9 lässt er sich wiederholen.
- Neu im Livebild ist der Formfilter: Ein Objekt zählt erst, wenn es in 4 von 5 Bildern als Würfel bzw. Münze erkannt wurde. Unbekannte Formen werden ignoriert.

Alle Einzelzahlen (pro Klasse, Stufe 1, Stufe 2) stehen in `zahlen.md` und `ergebnisse.csv`.
