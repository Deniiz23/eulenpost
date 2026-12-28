# Die Große Halle bauen

`hall.py` beschreibt die Halle samt Front und Treppe in den Hof, `gate.py` die geschnitzten Tore und den Bauschmuck darüber. Daraus entstehen zwei Fassungen: eine mit allen Profilen und Steinen für Cycles und eine grobe für das Handy. `render.py` nimmt die feine Fassung in Teilen auf, jedes Licht einzeln. `build.py` legt diese Aufnahmen auf die grobe Fassung und schreibt `public/models/hall.glb`. Die Halle ist ein eigener Entwurf.

```sh
tools/make.sh hall
```

Zum Probieren nur einzelne Aufnahmen, mit weniger Strahlen:

```sh
cd tools
uv run python hall/render.py .cache/hall 32 end floor
uv run python hall/render.py .cache/hall 64 leaf lion badger snake eagle   # nur die Tore, eine Minute
uv run python hall/build.py .cache/hall ../public/models/hall.glb
```

- Maße wie in der App: x nach rechts, y nach oben, Tür bei z = 0, Stirnwand bei z = -48, Boden bei y = 0, Pflaster des Hofes bei y = -3. `CUP` muss zu `src/scene/passage.ts` passen. `SEAT` ist der Platz, von dem ein Handy im Hochformat am Ende auf den Pokal schaut.
- `shapes.py` formt: Profile entlang einer Linie, gedrehte Körper, Flächen mit Löchern. `Shape.rough` ist, um wie viele Meter die grobe Fassung abweichen darf. `paint.py` malt Mauerwerk und Buntglas, `scene.py` füllt Blender mit Material und Licht.
- `charts.py` legt fest, von wo jedes Teil aufgenommen wird: von dort, wo der Flug es am besten sieht. Deshalb wirken Profile und Spiegelungen auf glatten Flächen echt, aber nur von dieser Seite. Wer die Flugbahn ändert, muss neu aufnehmen. Die Stirnseite (`end`) ist von `SEAT` aus aufgenommen und wird im Shader wie ein Lichtbild auf Chor und Podest geworfen.
- Die Tore sind Höhenbilder in Zentimetern: `carving.py` hat die Werkzeuge (Striche, Blätter, Beeren, Ton), `beasts.py` die vier Tiere, `gate.py` baut daraus einen Flügel mit Rahmen, Schilden und Eisenbändern und altert das Holz. Gezeichnet wird immer der rechte. Der linke ist sein Spiegelbild, nur die Tafeln der Tiere hat jeder für sich. Löwe und Dachs, für die Farben der beiden Spieler, gehören an die Mitte, und alle Tiere schauen dorthin.
- Die Tore haben keine fertige Aufnahme. Ihre drei Bilder sind die Farbe des Holzes, die Richtung jeder Stelle mit ihrer Höhe, und das Licht der beiden Feuer, links in Rot und rechts in Blau. `createWood` in `src/scene/hall/stone.ts` macht daraus Holz, das auf das Flackern, die Eule und das Licht der Halle reagiert, auch während sich die Flügel drehen.
- Draußen ist nur die rechte Hälfte von Portal und Treppe aufgenommen, die linke spiegelt sie. Der Giebel mit der Rose und die Leiste mit den vier Schilden sind ganz im Bild.
- Türme, Flügel und Feuer des Hofes stehen in `tools/castle/ward.py`. Bei den Aufnahmen von draußen sind sie dabei, damit ihr Licht und ihre Schatten auf der Front liegen, zu sehen sind sie auf den Aufnahmen nicht.
- Jede andere Aufnahme besteht aus drei Bildern: Kerzen und Feuer, Mond und Buntglas, und eines mit dem Licht des Pokals in Rot (draußen dem Licht aus der offenen Tür) und Tageslicht in Grün, das dem Feuerwerk dient. `src/scene/hall/` mischt sie, malt den Himmel und lässt Flammen und Banner sich bewegen.
- Dreiecke, die auf keiner Aufnahme zu sehen sind, fehlen in der Datei. Löcher findet man, indem man in `src/scene/stage.ts` kurz `renderer.setClearColor(0xff00ff)` setzt.
- Kerzen und Feuer liegen als Punkte in der Datei, von hinten nach vorn sortiert. `in_the_way` hält in der Schlussansicht Überschrift, Stundengläser und Pokal von Kerzen frei, `src/scene/hall.test.ts` prüft es.
- `public/stills/hall-tall.webp` und `hall-wide.webp` zeigen die Schlussansicht ohne Pokal und Texte, für Geräte ohne 3D. Nach einer Änderung an der Halle neu aufnehmen, mit 393 x 852 und 1280 x 800 Punkten. Dafür in `src/scene/award.ts` kurz `cup.object.visible = false` und `strength: 0` setzen und die Texte der Seite unsichtbar machen. Ohne 3D rückt der Pokal am Ende nach oben. Damit er dann auf dem Sockel steht, bekommt `.cup` im Querformat vor der Aufnahme `translate: 0 -72px`.
