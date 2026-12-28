# Stundengläser rendern

`render.py` rendert den Rahmen aus Gold und Glas (`frame`), die Steine beider Kolben (`rubies` für das rote Haus, `ambers` für das goldene) und deren gehäufte Oberfläche (`rubies-top`, `ambers-top`). Rahmen und Steine haben dieselbe Kamera. Die Seite legt sie übereinander, schneidet die Steine auf Höhe des Punktestands ab und verdeckt den Schnitt mit der Oberfläche (`.gems` in `src/styles/game.css`).

```sh
tools/make.sh hourglass
```
