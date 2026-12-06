# Kielwasser 🧭

**Pragmatisches Wasserstraßen-Routing für Binnenreviere – ohne unfreiwillige Landgänge.**

`Kielwasser` (bzw. das Herzstück `routing.py`) ist ein leichtgewichtiges Routing-Tool auf Basis von **BRouter** und **OpenStreetMap**-Daten. Es wurde für kleinere Sport- und Wanderboote entwickelt, die auf Flüssen, Kanälen und Seen unterwegs sind – und dabei weder von „Schiffs-Autobahnen“ noch von unvollständig getaggten Wasserflächen ausgebremst werden wollen.

---

## Worum geht's?

Standard-Router (und manchmal auch unmodifizierte OSM-Wasserprofile) haben auf dem Wasser ein paar bekannte Eigenheiten:
* **Ufer-Kleben:** Große Seen und Flussaufweitungen sind in OSM oft als Fläche (`natural=water`), aber nur mit einer dünnen Linie am Rand als routbarer Weg (`waterway=*`) hinterlegt.
* **Sackgassen & Geisterinseln:** Verwinkelte Kanal- und Seensysteme (wie rund um Havel, Potsdam oder niederländische Binnenreviere) führen bei kleinen Tagging-Fehlern schnell zu `target island detected` oder abgebrochenen Teilrouten.
* **Kein Bock auf Rhein & offene See:** Für ein kleines Boot zählt nicht die schnellste Frachtschiff-Route, sondern geschütztes Binnenwasser, Strömung mitnehmen und schöne Nebenstrecken.

`Kielwasser` setzt genau hier an: Es zerlegt geplante GPX-Routen in Segmente, schickt sie durch BRouter (`waterway_nomod`-Profil) und fängt kaputte OSM-Stellen pragmatisch ab, damit am Ende trotzdem ein sauberer, durchgängiger Track für **OpenCPN** oder **Freeboard** herauskommt.

---

## Features

* **Segmentbasiertes BRouter-Routing:** Routet GPX-Wegpunktlisten zuverlässig Stück für Stück über lokale OSM-Kacheln.
* **Fehlertolerante Fallbacks:** Erkennt BRouter-Abbrüche (`target island detected`, `no track found` oder 1-Punkt-Ausgaben durch unglücklich gesetzte Wegpunkte) und überbrückt problematische Abschnitte sauber, statt das gesamte Routing abzubrechen.
* **Revier-Profil (`waterway_nomod`):** Optimiert für Sportboote/Wanderboote – vermeidet unnötig große offene Gewässer und bevorzugt geschützte Flüsse und Kanäle.
* **Direkt kompatibel:** Erzeugt standardkonforme GPX-Tracks für die direkte Weiterverwendung in OpenCPN, Signal K / Freeboard-SK.

---

## Projektstruktur

```text
kielwasser/
├── routing.py              # Hauptskript: GPX einlesen, BRouter ansteuern, Fallbacks & Merge
├── profiles/
│   └── waterway_nomod.brf  # Angepasstes BRouter-Profil für Binnenwasserstraßen
├── routes/                 # Eingabe-Wegpunkte und fertige GPX-Tracks
└── README.md
```

---

## Schnellstart

1. **Voraussetzungen prüfen:**
   * Python 3.x
   * Lokale BRouter-Installation (inkl. passender `.rd5`-Kartendaten für dein Revier)
   * Angepasstes Profil (`waterway_nomod.brf`) im BRouter-Profilordner

2. **Route berechnen:**
   ```bash
   python3 routing.py --input routes/wegpunkte.gpx --output routes/fertige_route.gpx
   ```

3. **In OpenCPN / Freeboard prüfen:**
   Fertige GPX-Datei laden, eventuelle Fallback-Brücken kurz auf der Seekarte gegenprüfen – Leinen los.

---

## Roadmap / Spinnereien für lange Winterabende

* [ ] **Wasserflächen-Grid-Generator:** Aus OSM-Wasserpolygonen (`natural=water`) ein eigenes 8-Wege-Routing-Raster mit Ufer-Puffer erzeugen, um endlich diagonal den kürzesten Weg über große Seen abzukürzen – statt brav der Mittellinie entlangzutuckern.
* [ ] **Auto-Snap auf Hauptfahrwasser:** Wegpunkte, die versehentlich im Schilf, auf einem Deich oder in einem isolierten Altarm gelandet sind, vor dem BRouter-Aufruf automatisch auf die nächste gültige Fahrwasserkante ziehen.
* [ ] **Brückenhöhen- & Schleusen-Check:** Warnhinweise aus OSM-Tags (`maxheight`, `lock=yes`) direkt als Wegpunkt-Kommentar ins GPX schreiben.

---

## Lizenz

Frei zur Verwendung für alle, die lieber auf dem Wasser als im Code-Debugger feststecken.