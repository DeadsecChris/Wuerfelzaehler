# Vortrag Würfel-Zähler: Stichpunkte

Team: Christian Maschke (Training/Code), Niklas Bäricke (Aufbau/Bilder)
Präsentation: 16.12.2026 · Stand der Stichpunkte: 09.12.2026

> Aufbau: Erst die Idee, dann **wie das Programm erkennt** (Schritt 1 und 2, läuft bei jedem Bild), dann **wie die KI besser wurde** (Schritt 3 und 4, Ablauf im Projekt), am Ende Ergebnisse und Fazit.

---

## 0. Einstieg: Worum geht es?

- Spiel: 3 Würfel + 1 Münze werfen
  - **Kopf** → Augen addieren (3–18)
  - **Zahl** → Augen multiplizieren (1–216)
- Unsere KI erkennt den Wurf per Kamera und zeigt das richtige Ergebnis an (Schiedsrichter / Cheat-Hilfe)
- Vorgaben: **selbst und lokal trainiert**, ohne Teachable Machine, ohne Cloud
- Unser eigenes Ziel (mehr als im Lastenheft):
  - **farbunabhängig**, möglichst beliebige Standardwürfel
  - Würfel über die **Form** finden, Augenzahl über den **Kontrast** innerhalb der Form
- Werkzeuge: Python, Ultralytics YOLO11 (PyTorch), OpenCV, Albumentations, Label Studio
- Kamera: Laptop-/USB-Webcam, später Handy über DroidCam (WLAN)

## Überblick: Zwei Stufen statt einer großen KI

```
Kamerabild ──► Stufe 1: Wo ist ein Würfel / eine Münze? (Rahmen)
                   │
                   └─► je Rahmen: Ausschnitt in Graustufen
                           │
                           └─► Stufe 2: Welche Klasse? (augen_1–6, kopf, zahl)
                                   │
                                   └─► Plausibilität + Ergebnis (Summe oder Produkt)
```

- Ursprünglich geplant: ein Modell mit 8 Klassen (`wuerfel_1` … `muenze_zahl`)
- Umgebaut am 16.11.: **Ober- und Unterklassen**
  - Stufe 1 muss nur 2 Dinge unterscheiden (Würfel, Münze)
  - Stufe 2 schaut sich nur den kleinen Ausschnitt an
  - Vorteil: jede Stufe hat eine einfache Aufgabe, und wir können sie getrennt messen und verbessern
- Keine von Hand gebauten Merkmale: Beide Modelle sind CNNs und lernen ihre Merkmale selbst aus den Pixeln

---

## Schritt 1: Rahmenerkennung (Stufe 1)

**Aufgabe:** Im ganzen Kamerabild alle Würfel und Münzen finden und einen Rahmen drumherum zeichnen.

- Modell: **YOLO11n** (Objekterkennung, 2,6 Mio. Parameter, 5,5 MB)
- Eingabe: ganzes **Farbbild**, auf 640 × 640 Pixel skaliert
  - Für die KI eine Zahlenmatrix 3 × 640 × 640 (Rot, Grün, Blau, Werte 0–1)
- Zu jedem Bild gehört die Lösung (Label): Klasse + Rahmen (Mitte x/y, Breite, Höhe)
  - **Einzelfotos: kein Labeln von Hand!** Klasse kommt aus dem Ordnernamen, den Rahmen sucht `datensaetze.py` automatisch über den Kontrast zum Untergrund (128 von 128 Rahmen gefunden, die ersten 101 mit dem Auge kontrolliert)
  - Nur Wurfbilder mit mehreren Objekten werden in Label Studio gelabelt
- **Damit die KI nicht auf die Farbe setzt:** Bildvariation (Data Augmentation)
  - pro Foto 3 künstliche Varianten: Drehung, Helligkeit, Kontrast, Zuschnitt, Rauschen, Unschärfe, **zufällig Graustufen**, **Farbton verschoben**
  - im Training zusätzlich: Sättigung, Helligkeit, Mosaik aus 4 Bildern
  - **kein Spiegeln**, weil eine gespiegelte Münze nicht echt aussieht
  - Beispiel Probelauf: aus 95 Fotos wurden 380 Trainingsbilder
- **Transfer Learning:** Start nicht bei null, sondern vom vortrainierten `yolo11n.pt` (kennt schon allgemeine Fotos)
- Lernen: Faltungsschichten erkennen erst Kanten und Ecken, dann Formen (Würfelecken, Punkte), am Ende ganze Objekte. Fehler zum Label → Backpropagation → Gewichte nachstellen, über viele Epochen

**Ergebnisse Stufe 1**

| Zeitpunkt | Daten | Ergebnis auf Testbildern |
|---|---|---|
| 25.11. Probelauf (Laptop-CPU, 53 Min.) | 128 Fotos | 100 % gefunden, 100 % richtige Oberklasse, 0 Fehlalarme, mAP50 99,5 % |
| 04.12. volles Training (Gaming-PC, RTX 4070 Ti) | 270 Teachbilder | mAP50 100 %, val 99,7 % (Early-Stop nach 46 Epochen) |

- Rahmen um Münzen sitzen genauer (95 % Überlappung) als um Würfel (87 %), weil ein schräger Würfel keine eindeutige Kante hat
- Fazit: **Finden ist schon nach dem ersten Probelauf gelöst**

---

## Schritt 2: Klassenbestimmung (Stufe 2)

**Aufgabe:** Für jeden gefundenen Rahmen bestimmen, was es genau ist.

- Modell: **YOLO11n-cls** (Klassifizierer, 1,5 Mio. Parameter, 3,2 MB)
- Eingabe: der ausgeschnittene Würfel bzw. die Münze, in **Graustufen**, 96 × 96 Pixel
  - Graustufen = nur Helligkeits- und Kontrastmuster zählen (Augenanordnung, Münzprägung), Farbe spielt keine Rolle
- 8 Klassen: `augen_1` … `augen_6`, `kopf`, `zahl`
- **Plausibilitätsprüfung:** Ein Würfel kann nur 1–6 sein, eine Münze nur Kopf oder Zahl
- **Münze mit drei Antworten:** Zahl ab 80 %, Kopf bis 20 %, dazwischen „unsicher“
- **Festhalten im Livebild:** Jedes Objekt wird über mehrere Kamerabilder verfolgt. Erst wenn die Klasse mehrere Bilder lang gleich bleibt, wird sie „fest“ (grün). Das Ergebnis erscheint erst, wenn alle Objekte fest sind → kein Flackern

**Problem im Probelauf und Lösung**

- Probelauf 25.11.: Stufe 2 hatte nur 24 Sekunden Training → nur **56 %** richtig (nur Stufe 2) bzw. 75 % (ganze Kette)
  - typische Fehler: viele Augen verwechselt (5 ↔ 6, 4 → 5)
- Lösung: jeder Ausschnitt bekommt **3 gedrehte Kopien** (90°, 180°, 270°) → 4-mal so viele Trainingsdaten, mehr Epochen
  - Ergebnis: **56 % → 81 %** auf den Testbildern, val 100 %, nur ca. 4 Minuten Rechenzeit
  - Restfehler nur noch bei 5 und 6 Augen (KI „übersieht“ eng stehende Punkte)
- 04.12. volles Training auf dem Gaming-PC: val **94 %**, Testbilder **16 von 16** richtig (Achtung: nur 2 Bilder pro Klasse)

**Kontrast-Zählung (Idee von Chris)**

- Plan: klassische Bildverarbeitung ohne Training als „zweite Meinung“ für die Augenzahl
  - Graustufen, Kontrast ausgleichen (CLAHE), dunkle/helle Punkte als Blobs suchen und zählen
  - Wenn KI und Zählung sich widersprechen → „unsicher“
- Stand: **im Konzept geplant, im Programm noch nicht eingebaut**. Die KI-Stufe 2 hat das Problem mit 5/6 Augen über mehr und bessere Bilder gelöst
  - *(Vor dem Vortrag entscheiden: einbauen oder als Ausblick nennen)*

---

## Schritt 3: Aktives Teachen im Testmodus

**Idee:** Die KI lernt aus ihren eigenen Fehlern im echten Aufbau (Prinzip wie bei unserem Schere-Stein-Papier-Projekt).

- Warum? Fotos vom weißen Tisch reichen nicht: Live mit Handykamera (DroidCam, 25.11.) war die Augenzahl noch unsicher, die Münze lichtabhängig
- Ablauf in `live.py` (Livebild):
  - **B = Bestätigen:** Bild wird eingefroren: „Stimmt das ganze Würfelbild?“ J = alles richtig → speichern
  - **K = Durchgehen:** Objekte werden der Reihe nach markiert, je Objekt bestätigen oder korrigieren (1–6, K = Kopf, Z = Zahl)
  - Hat Stufe 1 Würfel und Münze verwechselt, wird auch die Oberklasse mit korrigiert
  - **R = Rahmen falsch:** Bild geht zum Nachlabeln in Label Studio
  - **T:** gespeicherte Bilder gehen wahlweise zu den Teach- oder Testbildern
- Gespeichert wird **Bild + fertiges Label** → kein Labeln von Hand nötig, der Mensch bestätigt nur
- Bilder sammeln sich zuerst lokal im **`live_speicher`**, über mehrere Sitzungen
- Jede Bewertung (richtig/falsch) landet in `live_protokoll.csv` → daraus lässt sich die Live-Trefferquote ablesen
- Ergebnis: Bis zum 04.12. kamen so **79 Live-Würfe** in den Datensatz, aufgenommen genau im späteren Spielaufbau

---

## Schritt 4: Wiederholtes Nachtrainieren mit Ergebnisberichten

**Idee:** Kleine Lernrunden statt jedes Mal alles neu.

- `einlernen.py` (Startmenü → 8 „Live-Bilder einlernen“):
  1. Datensätze neu bauen: alle Fotos + die neuen Live-Bilder
  2. Neue Bilder zählen in Stufe 2 **dreifach**, alte laufen mit, damit nichts vergessen wird
  3. Stufe 2 wird vom **bisherigen Modell aus weitertrainiert** (30 Epochen), altes Modell wird gesichert
  4. Erst wenn das Training geklappt hat, wandern die Bilder in den normalen Bilderbestand (OneDrive)
- Für große Änderungen gibt es weiter das **volle Training** beider Stufen (Startmenü → 6)
- **Gaming-PC** (RTX 4070 Ti) statt Laptop-CPU:
  - Probelauf Stufe 1 auf dem Laptop: 53 Min. für 20 Epochen
  - volles Training beider Stufen auf dem Gaming-PC: **ca. 7 Minuten**
- Nach jeder Runde: **Ergebnisbericht** mit Testbildern, die die KI nie gesehen hat (ehrliche Zahlen), und Konfusionsmatrix

**Verlauf der Lernrunden**

| Datum | Was | Daten | Ergebnis Stufe 2 (Testbilder) |
|---|---|---|---|
| 25.11. | Probelauf (Laptop) | 128 Fotos | 56 % (nur Stufe 2), 75 % ganze Kette |
| 25.11. | Stufe 2 mit gedrehten Kopien | 128 Fotos | **81 %** |
| 02.12. | neue Fotos im Live-Aufbau mit Lichtwechsel | 207 Fotos | 81 % (alte Testfotos), val 100 % |
| 04.12. | erstes volles Training auf dem Gaming-PC | 270 Teachbilder inkl. 79 Live-Würfe | **16/16**, val 94 % |
| 04.12. | Live-Bilder eingelernt (`einlernen.py`) | + neue Live-Bilder | Modell aktualisiert |
| 09.12. | Datenstand | **276 Teachbilder** (191 Einzel, 85 Wurf), **35 Testbilder** | → Abschlusstest |

---

## 5. Abschlusstest *(Platzhalter, folgt)*

- Großer Test mit ca. **20 % Testbildern**, die die KI nie gesehen hat (Testwürfel T1/T2 dabei)
- [ ] Trefferquote Stufe 1 (Rahmen gefunden, Fehlalarme)
- [ ] Trefferquote Stufe 2 je Klasse
- [ ] **Konfusionsmatrix** (Zeile = echte Klasse, Spalte = Antwort der KI)
- [ ] Anteil vollständig richtig erkannter Würfe (Ziel laut Lastenheft: **≥ 90 %**)
- [ ] Vergleich zum Probelauf vom 25.11.

---

## 6. Fazit und Lehren

- **Zwei Stufen** haben sich gelohnt: Finden war schnell gelöst, die Arbeit steckte im Lesen der Augenzahl
- **Daten schlagen Rechenzeit:** gedrehte Kopien und Fotos im echten Aufbau haben mehr gebracht als längeres Training
- **Wenig Handarbeit:** Einzelfotos ohne Labeln, Live-Bilder mit fertigem Label durch Bestätigen
- **Farbunabhängig** durch Graustufen und Farbtonverschiebung: Die KI lernt Form und Kontrast, nicht die Farbe
- **Ehrlich messen:** Testbilder getrennt halten. Kleine Stichproben (2 pro Klasse) schwanken stark, deshalb der große Abschlusstest
- Ausblick: Kontrast-Zählung als zweite Meinung, mehr verschiedene Würfel, alle Euro-Münzen
