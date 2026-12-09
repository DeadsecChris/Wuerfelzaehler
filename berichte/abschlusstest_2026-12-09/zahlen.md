# Abschlusstest: Zahlen

Datum: 09.12.2026 14:19  ·  Schwelle Stufe 1: 50%  ·  Modelle: stufe1.pt, stufe2.pt

## Gesamt

| | Wert |
|---|---|
| Testbilder | 62 |
| Testobjekte | 92 |
| richtig erkannt (Gesamtsystem) | 85 = **92,4 %** |
| davon unsicher | 0 |
| nicht gefunden | 0 |
| Fehlalarme | 2 |
| Stufe 2 allein richtig | 89 = 96,7 % |
| mittlere Überlappung (IoU) | 89,8 % |
| schlechteste Überlappung | 58,1 % |

## Nach Bildquelle

| Quelle | Bilder | ganz richtig | Objekte | richtig |
|---|---|---|---|---|
| einzel | 43 | 36 (83,7 %) | 43 | 38 (88,4 %) |
| wurf | 19 | 17 (89,5 %) | 49 | 47 (95,9 %) |

## Pro Klasse (Gesamtsystem)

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

## Konfusionsmatrix Gesamtsystem (Zeilen = echt, Spalten = Programm)

| echt \ Programm | 1 | 2 | 3 | 4 | 5 | 6 | Kopf | Zahl | unsicher | nicht gefunden |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 12 | · | · | · | · | · | · | · | · | · |
| 2 | · | 9 | · | 2 | · | · | · | · | · | · |
| 3 | · | · | 11 | 1 | · | · | · | · | · | · |
| 4 | · | · | · | 12 | · | · | · | · | · | · |
| 5 | · | · | · | · | 13 | 1 | · | · | · | · |
| 6 | · | · | · | · | 1 | 9 | · | · | · | · |
| Kopf | · | · | · | · | · | · | 9 | 2 | · | · |
| Zahl | · | · | · | · | · | · | · | 10 | · | · |
| Fehlalarm | 2 | · | · | · | · | · | · | · | · | · |
