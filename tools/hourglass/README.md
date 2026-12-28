# Stundengläser rendern

`render.py` rendert den Rahmen aus Gold und Glas (`frame`), die Steine beider Kolben (`rubies`, `ambers`, `sapphires`, `emeralds`, je Haus eine Farbe) und deren gehäufte Oberfläche (`rubies-top` und so weiter). Rahmen und Steine haben dieselbe Kamera. Die Seite legt sie übereinander, schneidet die Steine auf Höhe des Punktestands ab und verdeckt den Schnitt mit der Oberfläche (`.gems` in `src/styles/game.css`).

```sh
tools/make.sh hourglass
```
