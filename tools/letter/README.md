# Umschlag, Siegel und Pergament rendern

`render.py` baut den Brief in Blender und rendert jede Lage einzeln, damit er sich in der Szene öffnen kann.

| Lage | Inhalt | Datei in `public/textures` |
|---|---|---|
| `back` | Rückwand, innen mit Futter | `envelope-back` |
| `pocket` | Vorderseite ohne Klappe | `envelope-pocket`, `envelope-pocket-normal` |
| `shaded` | Vorderseite im Schatten der Klappe, nur für `shadow.py` | `envelope-shadow` |
| `flap`, `lining` | Klappe außen und innen | `envelope-flap`, `envelope-flap-normal`, `envelope-lining` |
| `seal` | Wachssiegel | `seal`, `seal-normal` |
| `parchment` | Blatt mit zwei Falzen | `parchment` |

Die Schrift auf dem Siegel ist IM Fell English aus dem Paket `@fontsource/im-fell-english`.

```sh
tools/make.sh letter
```
