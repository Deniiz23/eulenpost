# Hauspokal modellieren

`build.py` formt den Pokal, vereinfacht ihn für das Handy und backt die Feinheiten in zwei Texturen. Licht, Kristall und Flamme entstehen erst in `src/scene/cup.ts`. Der Pokal ist ein eigener Entwurf.

```sh
tools/make.sh cup
```

- `clay.py` ist die Modelliermasse: weiche Formen als Abstandsfelder und das Netz darum. `dragon.py` formt den Drachen, `mount.py` die silberne Fassung.
- Modelliert ist nur ein Sechstel: ein halber Drache und das Silber von seiner Mitte bis zur Mitte der nächsten Seite. Die Datei wiederholt es gedreht und gespiegelt, deshalb reichen 1024 px für Schuppen und Gravur. Nur die Schwänze winden sich um den Stiel und sind ganz.
- Erste Textur: Normalen im Raum des Modells. Das geht, weil sich nichts verbiegt, und es braucht keine Tangenten.
- Zweite Textur: Rot ist die Verdeckung, Grün der Abrieb (0 angelaufen, 1 blank), Blau das Leuchten der Augen (0 ist Silber, die Pupille liegt knapp darüber).
- `STEM`, `BOWL` und `RIM` in `src/scene/cup.ts` sind Höhen im fertigen Modell und müssen zu `mount.py` passen.
- `src/scene/cup.test.ts` prüft Dateigröße, Dreiecke und Höhe.
- `picture.html` macht aus dem fertigen Pokal das freigestellte Bild `public/textures/house-cup.webp`, das die Seite ohne 3D zeigt: `npm run dev`, `/tools/cup/picture.html` öffnen, das Bild speichern, dann `cwebp -q 86 -alpha_q 92 -resize 0 760 house-cup.png -o ../../public/textures/house-cup.webp`. Die Seite nennt Höhe und Mitte des Bildes in Metern, sie stehen als `PICTURE` in `src/scene/award.ts`.
