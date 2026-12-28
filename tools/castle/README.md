# Das Schloss bauen

Das Modell für den Flug der Siegerehrung: Burg, Fels, Wald, Bootshaus und der obere Hof vor der Großen Halle. Türme und Mauern stehen dort, wo sie im Bild des Tals stehen (`tools/landscape/render.py`), damit das Modell vom Ufer aus deckungsgleich mit dem Bild ist. Das Schloss ist ein eigener Entwurf.

```sh
tools/make.sh castle
```

Der Reihe nach laufen `scans.py` (lädt die Aufnahmen), `path.mjs` (die Flugbahn als Zahlen), `tiles.py` (Stein, Schiefer, Fels, Pflaster, Fenster), `sprites.py` (Bäume), `air.py` (Berge und Wolken), `light.py` und `build.py`. Zwischenergebnisse liegen in `tools/.cache/castle`, die Aufnahmen darin unter `scans`. Alle stammen von [Poly Haven](https://polyhaven.com) und sind CC0:

| Name | Als | Wofür |
|---|---|---|
| `medieval_blocks_03`, `roof_slates_03`, `rock_face_03`, `mossy_rock` | Texturen, JPG | `tiles.py`: Farbe und Oberfläche von Stein, Schiefer und Fels |
| `coastal_cliff_04`, `namaqualand_cliff_02` | glTF | `land.py`: die Klippen am Ufer und unter der Burg |
| `fir_tree_01`, `pine_tree_01` | glTF | `sprites.py`: Bilder der Bäume |

- `castle.py` baut die Burg, `ward.py` den oberen Hof, `shore.py` Bootshaus, Steg und Weg, `land.py` Fels und Wald. `whole.py` setzt alles zusammen. `model.py` sammelt die Flächen, `picture.py` liest Fenster, Bäume und Land aus dem Bild des Tals.
- `light.py` sucht zuerst alle Dreiecke, die der Flug sieht, auf einem Handy und auf einem breiten Bildschirm. Die übrigen fehlen in der Datei. Je näher die Kamera einer Fläche kommt, desto feiner ist deren Licht. **Wer die Flugbahn ändert, muss das Schloss neu bauen**, sonst fehlen Mauern. Auch wo die Teile ein- und ausgeblendet werden, hängt an der Bahn: `COURT_SHOWS`, `SHORE`, `COURT_HIDES` und `PAVING_SHOWS` in `src/scene/castle.ts`, `HALL_SHOWS` und `HILLS_HIDDEN` in `award.ts`.
- Das Licht ist ein Bild mit drei Anteilen: Rot sind Fenster und Feuer, Grün der Mond, Blau der Himmel. `src/scene/castle.ts` gibt jedem seine Farbe und berechnet daraus die Schattierung der Fugen und Kanten. Der sichtbare Mond steht genau hinter dem Schloss und würde die Seite, die man sieht, nicht beleuchten. Das Mondlicht des Modells kommt deshalb von weiter links.
- Zum Probieren reichen `light.py` mit 48 statt 160 Strahlen und `build.py`, einzeln aufgerufen, zwei Minuten. Dabei bleiben `picture.npz`, `land.npz` und `seen.npy` vom letzten Mal gültig, außer nach einer Änderung an `tools/landscape/render.py` (die erste löschen), an `land.py` (die zweite) oder wenn etwas verschoben wurde (`light.py` mit `seen` am Ende). `tools/make.sh` rechnet immer alle neu.
- Die Front der Halle, ihre Treppe und die Feuer daran gehören zu `tools/hall`. Deren Aufnahmen enthalten das Licht und die Schatten des Hofes: Nach einer Änderung an `ward.py` auch dort neu aufnehmen.
- `src/scene/castle.test.ts` prüft Dateigröße, Dreiecke und den Abstand der Bahn zu Mauern und Bäumen.
