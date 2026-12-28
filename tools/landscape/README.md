# Schloss, See und Boote rendern

`render.py` baut die Szene in Blender, `boat.py` ein Boot als 3D-Modell. Das Schloss ist ein eigener Entwurf. Die Ergebnisse liegen als WebP in `public/textures/`.

```sh
tools/make.sh landscape
```

- `WIDTH`, `TOP` und `BOTTOM` müssen zu `PICTURE` in `src/scene/landscape.ts` passen.
- Das Licht des Boots ist in die Farben der Eckpunkte gebacken: Rot ist die Laterne, Grün die Nacht, Blau das Material. `src/scene/boats.ts` macht daraus Farben und lässt die Laterne flackern.
- `LANTERN` steht in `boat.py` und in `src/scene/boats.ts` und muss gleich sein.
