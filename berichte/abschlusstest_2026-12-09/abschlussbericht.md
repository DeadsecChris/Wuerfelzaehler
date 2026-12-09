# Abschlussbericht: großer Test mit 20 % Testbildern (09.12.2026)

Würfel-Zähler, Team Christian Maschke und Niklas Bäricke.
Getestet wurde das fertige Programm mit den Modellen vom 04.12.2026 (`stufe1.pt` aus dem vollen Training auf dem Gaming-PC, `stufe2.pt` nach dem Einlernen der Live-Bilder). Die Testbilder hat die KI vorher nie gesehen.

## Kurzfassung

| Was wird geprüft | Testobjekte | Ergebnis |
|---|---|---|
| **Gesamtsystem** (Kamerabild → Rahmen → Augenzahl/Kopf-Zahl) | 92 | **92,4 %** richtig (85 von 92) |
| Stufe 1: Würfel bzw. Münze **finden** | 92 | **100 %** gefunden, **100 %** richtige Oberklasse |
| Stufe 1: Fehlalarme | | **2**, beide am Bildrand (einer davon ein echter, angeschnittener Würfel) |
| Stufe 2 allein (Augenzahl/Kopf-Zahl auf dem echten Rahmen) | 92 | **96,7 %** richtig (89 von 92) |
| Münze Kopf/Zahl (Gesamtsystem) | 21 | **90,5 %** (19 von 21) |
| Würfel-Augenzahl (Gesamtsystem) | 71 | **93,0 %** (66 von 71) |
| Testbilder, auf denen **alles** stimmt | 62 Bilder | **85,5 %** (53 von 62) |

**Fazit:** Seit dem Probelauf am 25.11. (75 % richtig, Würfel-Augenzahl 67 %) hat sich das Programm deutlich verbessert. Würfel und Münze findet es jetzt zuverlässig (keiner übersehen). Die verbleibenden Fehler entstehen fast alle bei schräg fotografierten Würfeln, bei denen eine Seitenfläche mit im Bild ist, und bei kleinen, unscharfen Würfeln im DroidCam-Bild.

## 1. Testmenge

Abgemacht war: Die Testmenge soll 20 % der Gesamtmenge pro Klasse sein, also Test / (Teach + Test) = 20 %. Damit ist die Testmenge ein Viertel der eingeteachten Menge (aufgerundet).

| Klasse | eingeteacht (Objekte) | Test (Objekte) | Anteil Test |
|---|---|---|---|
| wuerfel_1 | 47 | 12 | 20,3 % |
| wuerfel_2 | 44 | 11 | 20,0 % |
| wuerfel_3 | 47 | 12 | 20,3 % |
| wuerfel_4 | 46 | 12 | 20,7 % |
| wuerfel_5 | 51 | 14 | 21,5 % (ein Foto mehr, bewusst drin gelassen) |
| wuerfel_6 | 40 | 10 | 20,0 % |
| muenze_kopf | 41 | 11 | 21,2 % |
| muenze_zahl | 40 | 10 | 20,0 % |
| **Summe** | **356** | **92** | **20,5 %** |

Die Testbilder kommen aus zwei Quellen:

| Quelle | Bilder | Objekte | Wie sie entstanden sind |
|---|---|---|---|
| Einzelfotos (`Testbilder/einzel/<klasse>`) | 43 | 43 | Handyfotos, ein Objekt pro Bild, weißer Tisch. 16 vom November, 27 neu am 09.12. |
| Wurfbilder (`Testbilder/wurf/live`) | 19 | 49 | Live-Bilder aus dem Testmodus (DroidCam, 640×480), bis zu 4 Objekte pro Bild, im Testmodus bestätigt bzw. korrigiert |

**Die Wahrheit (Referenz):** Bei den Wurfbildern kommen Klasse und Rahmen aus den Labeldateien. Bei den Einzelfotos kommt die Klasse aus dem Ordner, und den Rahmen sucht das Programm automatisch (wie beim Training). Bei 3 der neuen Fotos (IMG_4505, IMG_4516, IMG_4517) lag am Bildrand ein dunkler Stuhl. Die automatische Rahmensuche hat dort den Stuhl statt des Würfels erwischt. Für diese 3 Fotos wurde der Rahmen von Hand geprüft und als Labeldatei neben das Foto gelegt (`IMG_4505.txt` usw.). Ohne diese Korrektur hätte der Test 3 Würfel fälschlich als „nicht gefunden“ gezählt, obwohl die KI sie richtig gefunden hatte.

## 2. Wie getestet wurde

Das neue Skript `Wuerfelprogramm/abschlusstest.py` (über `starten.py` → 9) schickt jedes Testbild durch genau dieselbe Kette wie das Livebild (`live.py`):

1. **Stufe 1** (YOLO, 2 Klassen) sucht Würfel und Münzen, Schwelle 50 % wie im Livebild.
2. Jeder gefundene Rahmen wird als **Graustufen-Ausschnitt** an **Stufe 2** gegeben, den Klassifizierer mit 8 Klassen. Für Würfel zählt nur die beste Augenzahl. Bei Münzen gilt die Dreifach-Regel: ab 80 % Zahl → Zahl, bis 20 % → Kopf, dazwischen „unsicher“.
3. Jeder Rahmen der KI wird dem echten Objekt mit der größten Überlappung zugeordnet (mindestens 50 % Überlappung, IoU). Ein echtes Objekt ohne passenden Rahmen ist „nicht gefunden“. Ein Rahmen ohne echtes Objekt ist ein „Fehlalarm“.

Zusätzlich wird **Stufe 2 allein** geprüft: Dafür bekommt sie den Ausschnitt aus dem echten Rahmen. So sieht man, ob ein Fehler am Lesen liegt oder an einem ungenauen Rahmen.

## 3. Die große Konfusionsmatrix (Gesamtsystem)

![Konfusionsmatrix Gesamtsystem](matrix_gesamt.png)

Zeilen = echte Klasse, Spalten = was das Programm angezeigt hat. Grün ist richtig, rot ist falsch.

| echt \ Programm | 1 | 2 | 3 | 4 | 5 | 6 | Kopf | Zahl | unsicher | nicht gefunden |
|---|---|---|---|---|---|---|---|---|---|---|
| **1** (12) | **12** | · | · | · | · | · | · | · | · | · |
| **2** (11) | · | **9** | · | 2 | · | · | · | · | · | · |
| **3** (12) | · | · | **11** | 1 | · | · | · | · | · | · |
| **4** (12) | · | · | · | **12** | · | · | · | · | · | · |
| **5** (14) | · | · | · | · | **13** | 1 | · | · | · | · |
| **6** (10) | · | · | · | · | 1 | **9** | · | · | · | · |
| **Kopf** (11) | · | · | · | · | · | · | **9** | 2 | · | · |
| **Zahl** (10) | · | · | · | · | · | · | · | **10** | · | · |
| **Fehlalarm** | 2 | · | · | · | · | · | · | · | · | · |

So liest man die Matrix:
- **Kein Würfel wurde für eine Münze gehalten und umgekehrt.** Die Oberklasse (Stufe 1) ist fehlerfrei.
- Die Würfelfehler liegen **direkt neben der Diagonale**: 2→4, 3→4, 5→6, 6→5. Die KI verwechselt also Augenzahlen mit ähnlichem Muster, nicht beliebige.
- Die Spalten „unsicher“ und „nicht gefunden“ sind leer: Die KI hat jedes Objekt gefunden und bei keiner Münze gezögert.

## 4. Kennzahlen pro Klasse

- **Recall:** Wie viele der echten Objekte dieser Klasse richtig erkannt wurden.
- **Präzision:** Wenn das Programm diese Klasse anzeigt, wie oft sie stimmt.
- **F1:** Mittelwert aus beiden (harmonisches Mittel), eine Gesamtnote pro Klasse.

| Klasse | Objekte | richtig | Recall | Präzision | F1 | Stufe 2 allein |
|---|---|---|---|---|---|---|
| wuerfel_1 | 12 | 12 | 100,0 % | 85,7 % | 92,3 % | 100,0 % |
| wuerfel_2 | 11 | 9 | 81,8 % | 100,0 % | 90,0 % | 90,9 % |
| wuerfel_3 | 12 | 11 | 91,7 % | 100,0 % | 95,7 % | 91,7 % |
| wuerfel_4 | 12 | 12 | 100,0 % | 80,0 % | 88,9 % | 100,0 % |
| wuerfel_5 | 14 | 13 | 92,9 % | 92,9 % | 92,9 % | 100,0 % |
| wuerfel_6 | 10 | 9 | 90,0 % | 90,0 % | 90,0 % | 90,0 % |
| muenze_kopf | 11 | 9 | 81,8 % | 100,0 % | 90,0 % | 100,0 % |
| muenze_zahl | 10 | 10 | 100,0 % | 83,3 % | 90,9 % | 100,0 % |

Auffällig: Die **4** sammelt Fehler ein (3 Objekte wurden fälschlich als 4 gelesen, deshalb Präzision 80 %). Die Präzision der **1** sinkt nur wegen der 2 Fehlalarme am Bildrand.

## 5. Stufe 1: Rahmenerkennung

![Konfusionsmatrix Stufe 1](matrix_stufe1.png)

| | Würfel | Münze | nicht gefunden |
|---|---|---|---|
| echter Würfel (71) | **71** | · | · |
| echte Münze (21) | · | **21** | · |
| Fehlalarm | 2 | · | · |

| Kennzahl | Wert |
|---|---|
| gefunden (Recall) | **100 %** (92 von 92) |
| richtige Oberklasse | **100 %** |
| mittlere Überlappung mit dem echten Rahmen | **89,8 %** |
| schlechteste Überlappung | 58,1 % (Münze IMG_4522) |
| Sicherheit der KI bei ihren Rahmen | 53–93 %, im Mittel 79 % |

Die 2 Fehlalarme:
- **IMG_4323:** Am rechten Bildrand liegt ein zweiter, angeschnittener (cremefarbener) Würfel. Die KI hat ihn richtig als Würfel erkannt. Er zählt nur als Fehlalarm, weil auf einem Einzelfoto nur ein Objekt erwartet wird. Eigentlich ist das kein Fehler der KI, sondern des Fotos.
- **IMG_4520:** Am rechten Rand ist ein dunkler Gegenstand (Stuhl/Kante) angeschnitten, Sicherheit nur 53 %, also knapp über der Schwelle. Das ist ein echter Fehlalarm.

## 6. Stufe 2 allein: Augenzahl und Kopf/Zahl lesen

![Konfusionsmatrix Stufe 2](matrix_stufe2.png)

Auf dem echten Rahmen liest Stufe 2 **89 von 92 (96,7 %)** richtig. Münzen sind hier fehlerfrei (21 von 21). Falsch sind nur 2→4, 3→4 und 6→5.

Der Vergleich mit dem Gesamtsystem zeigt, woher die Fehler kommen:

| Fehler im Gesamtsystem | Stufe 2 auf dem echten Rahmen | Ursache |
|---|---|---|
| Kopf → Zahl (IMG_4522, IMG_4525) | richtig (Kopf) | Der Rahmen der KI ist etwa 30 % größer als die Münze. Im Ausschnitt ist die Münze dadurch kleiner und mehr Tisch drumherum. |
| 2 → 4 (IMG_4510) | richtig (2) | ebenso: etwas zu großer Rahmen, dazu schräger Blick |
| 5 → 6 (IMG_4517, nur 40 % sicher) | richtig (5) | etwas verschobener Rahmen, Würfel schräg mit sichtbaren Seitenflächen |
| 2 → 4 (IMG_4509) | falsch (4) | Stufe 2 selbst: schräg fotografiert, Augen der Seitenfläche werden mitgezählt |
| 3 → 4 (Wurfbild 18:32:47, 52 % sicher) | falsch (4) | kleiner roter Würfel auf orangem Karton, DroidCam-Schriftzug liegt über dem Würfel |
| 6 → 5 (Wurfbild 18:34:44, 100 % sicher) | falsch (5) | kleiner, unscharfer roter Würfel (ca. 40 Pixel), eine Augenreihe ist kaum zu sehen |

**4 der 7 Fehler** gehen also auf leicht ungenaue Rahmen zurück, **3** auf schwierige Bilder für Stufe 2. Bei 2 Fehlern war sich die KI selbst unsicher (40 % und 52 %). Im Livebild werden solche Würfel gelb statt grün markiert, man hätte sie also erkannt.

## 7. Nach Bildquelle

| Quelle | Bilder | alles richtig | Objekte | richtig |
|---|---|---|---|---|
| Einzelfotos (Handy) | 43 | 36 (83,7 %) | 43 | 38 (88,4 %) |
| Wurfbilder (DroidCam, live) | 19 | 17 (89,5 %) | 49 | 47 (95,9 %) |

Die Wurfbilder schneiden besser ab, obwohl mehrere Objekte im Bild liegen. Das passt dazu, dass Stufe 2 am 04.12. genau mit Live-Bildern aus diesem Aufbau nachtrainiert wurde. Die neuen Einzelfotos vom 09.12. sind dagegen eine etwas andere Lage (anderer Tisch, Stuhl im Bild, stärker schräge Würfel). Dass das Programm dort trotzdem 88 % schafft, zeigt, dass es nicht nur den Trainingsaufbau auswendig gelernt hat.

## 8. Vergleich mit dem Probelauf (25.11.2026)

| | 25.11. (Probelauf) | 09.12. (Abschlusstest) |
|---|---|---|
| Testobjekte | 16 | **92** |
| Gesamtsystem richtig | 75 % | **92,4 %** |
| Würfel-Augenzahl | 67 % | **93,0 %** |
| Münze Kopf/Zahl | 100 % (4 Objekte) | 90,5 % (21 Objekte) |
| Objekte gefunden | 100 % | 100 % |
| Fehlalarme | 0 | 2 (am Bildrand) |

Der Test ist jetzt fast sechsmal so groß. Ein einzelnes falsches Objekt ändert eine Klasse nur noch um 8 bis 10 Prozentpunkte statt um 50. Die Zahlen sind also deutlich belastbarer.

## 9. Was man verbessern könnte

1. **Rahmen enger machen:** 4 von 7 Fehlern verschwinden, wenn Stufe 2 einen genaueren Ausschnitt bekommt. Möglich wäre, den Rahmen von Stufe 1 vor dem Ausschneiden mit der Kontrastsuche (`finde_rahmen`) nachzuschärfen, oder Stufe 2 beim Training mit absichtlich zu großen Ausschnitten zu üben.
2. **Schräge Würfel:** mehr Teachfotos, auf denen Seitenflächen sichtbar sind, damit die KI lernt, nur die obere Fläche zu zählen.
3. **Auch bei Würfeln „unsicher“ anzeigen:** Bei der Münze gibt es die Dreifach-Regel schon. Würde man bei Würfeln unter 60 % Sicherheit „unsicher“ statt einer Zahl anzeigen, wären 2 der 7 Fehler zu „unsicher“ geworden. Dafür wäre nur 1 richtig gelesener Würfel (IMG_4516, 57 %) ebenfalls auf „unsicher“ gefallen. Das Programm würde also seltener etwas Falsches behaupten.
4. **Fotos ohne Störungen am Rand:** Kein Stuhl, keine Tischkante und keine weiteren Würfel am Bildrand. Das hätte beide Fehlalarme und die 3 Referenzprobleme verhindert.
5. **DroidCam:** Den Schriftzug „using droidcam.app“ abschalten bzw. die Kamera näher an den Tisch bringen, damit die Würfel größer als 40 Pixel sind.

## 10. Dateien

| Datei | Inhalt |
|---|---|
| `matrix_gesamt.png` | große Konfusionsmatrix Gesamtsystem |
| `matrix_stufe1.png` | Matrix Rahmenerkennung |
| `matrix_stufe2.png` | Matrix Stufe 2 allein |
| `zahlen.md` / `zahlen.json` | alle Kennzahlen, automatisch erzeugt |
| `ergebnisse.csv` | jedes Testobjekt einzeln (Bild, echt, Ergebnis, Überlappung, Sicherheit) |
| Fehlerbilder | jedes falsch erkannte Objekt mit Rahmen (grün = echt, rot = Fehler). Nicht im Repo, weil Bilder nicht ins Repo gehören. Sie entstehen beim erneuten Testlauf unter `fehler/`. |

Wiederholen: `starten.py` → **9** (oder `python abschlusstest.py`). Das Ergebnis landet in `berichte/abschlusstest_<datum>/`.
