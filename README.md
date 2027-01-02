# ÖV-Linienkarte

Interaktive Karte des öffentlichen Verkehrs: Bus-, Tram- und Bahnlinien lassen sich
einzeln ein- und ausblenden, erscheinen in ihren Linienfarben und liegen auf
gemeinsamen Strecken **nebeneinander** in einer Reihenfolge mit möglichst wenigen
Kreuzungen (LOOM-Verfahren).

## So funktioniert es

```
OSM-Auszug (.osm.pbf, Geofabrik)
   │  pipeline/build_network.py   TransitForge: saubere Linienverläufe + Haltestellen
   ▼
network.pkl
   │  pipeline/tf2loom.py         je Region zuschneiden, an Haltestellen zerlegen, Farben
   ▼
graph.json (LOOM-Liniengraph)
   │  topo                        überlappende Abschnitte zu einem Graphen zusammenlegen
   │  pipeline/clean_graph.py     Mini-Abschnitte (Dreiecke an Abzweigungen) zusammenziehen
   │  loom                        Reihenfolge der Linien je Abschnitt optimieren
   ▼
web/data/<region>/loom.json + lines.json
   │
   ▼
web/linienkarte.html              zeichnet versetzt, Ein-/Ausblenden im Browser
```

Ausblenden braucht keine neue Berechnung: Lässt man aus einer guten Reihenfolge
Linien weg, entstehen unter den übrigen keine neuen Kreuzungen. Die Karte schiebt
die sichtbaren Linien je Abschnitt einfach zusammen.

## Ordner

| Pfad | Inhalt |
|---|---|
| `pipeline/build_network.py` | TransitForge-Aufruf, mit Korrektur für den ersten Weg einer Linie (siehe Bekannte Probleme) |
| `pipeline/tf2loom.py` | Umwandlung TransitForge → LOOM-Format, Farben aus `config/farben.json` und OSM-Tag `colour` |
| `pipeline/clean_graph.py` | zieht Abschnitte unter 40 m nach topo zusammen (sonst Spitzkehren in der Karte) |
| `pipeline/gtfs_check.py` | Prüfliste: OSM-Linien gegen den Fahrplan (GTFS) |
| `pipeline/gtfs_find.py` | findet die neueste Fahrplandatei (opendata.swiss) |
| `pipeline/run_regions.py` | rechnet alle Regionen aus `config/regionen.json`, schreibt `web/data/` |
| `config/regionen.json` | Regionen (bbox, Verkehrsmittel, Parameter) |
| `config/farben.json` | feste Linienfarben aus offiziellen Plänen (Bern: Libero/Bernmobil, S-Bahn Bern) |
| `web/linienkarte.html` | Karte mit LOOM-Reihenfolge (lädt `web/data/`) |
| `web/live-welt.html` | Karte weltweit, lädt live über Overpass (ohne Versatz) |
| `web/live-bern.html` | erste Bern-Version, lädt live über Overpass (ohne Versatz) |
| `.github/workflows/regionen-rechnen.yml` | rechnet wöchentlich oder auf Knopfdruck und checkt `web/data/` ein |
| `docs/plan.md` | Projektplan und offene Punkte |
| `test/` | synthetisches Testnetz und Prüfskript |

## Konfiguration

**Regionen** – Die Karte zeigt die ganze Schweiz aus Teilregionen. Zusätzliche Rechtecke: `config/regionen.json`. Eine neue Region ist ein Eintrag mit `id`
(klein, ohne Leerzeichen), `name`, `bbox` [S, W, N, E] und den Parametern; danach den
Workflow mit dieser `id` starten (oder leer lassen = alle Regionen). Die Karte zeigt
neue Regionen im Auswahlfeld, sobald sie gerechnet sind.

**Betreibernamen** – `config/betreiber.json`. In OSM steht derselbe Betreiber oft unter
verschiedenen Namen (z. B. Bernmobil auch als «SVB» = Städtische Verkehrsbetriebe Bern,
RBS-Busse als «RBS Auto», PostAuto als «PAG»). `tf2loom.py` legt sie zu einem Namen
zusammen (Vergleich ohne Gross-/Kleinschreibung, nur der erste Wert bei «A;B»). Linien
desselben Betreibers mit gleicher Nummer werden dadurch zu einer Linie. Die
Originalnamen bleiben in `lines.json` unter `betreiber_osm`; die Karte zeigt in der
Fusszeile, welche Namen in der gewählten Region zusammengelegt wurden.
Nicht zusammengelegt wird eine Marke ohne Betreiber (z. B. «Moonliner» bei M19), solange
der fahrende Betrieb nicht bekannt ist.

**Farben** – `config/farben.json`. Feste Linienfarben aus offiziellen Plänen, je Regel mit
Verkehrsmittel, Betreiber (Regex), Gebiet und Nummer → Farbe. Sonst gilt das OSM-Tag
`colour`, sonst grau (in der Karte gestreift).

**Bahn und Strasse getrennt** – `run_regions.py` rechnet je Region zwei Graphen (Zug,
U-Bahn, Stadtbahn | Tram, Bus, Schiff) und führt sie erst für die Karte zusammen. Sonst
legt topo dort, wo Gleis und Strasse sich in spitzem Winkel nahe kommen, beide zu einem
Abschnitt zusammen (Bern Fischermätteli: S-Bahn knickte zur Bushaltestelle ab). Anpassbar
je Region über `gruppen` in `config/regionen.json`.

**Linienfarben** – Reihenfolge: offizieller Plan (`regeln` in `config/farben.json`), OSM, Hausfarbe des
Betreibers (`betreiberfarben`, dort anpassen), sonst grau. Neuer Plan: Farben mit
`pipeline/farben_aus_plan.py` auslesen, Regel ergänzen, dann `pipeline/farben_neu.py` – verteilt nur die
Farben neu, ohne LOOM. Offene Linien: `web/farben.html`.

**Ganze Schweiz in Teilregionen** – Bus, Tram und Schiff sind in Teilregionen aufgeteilt, die Bahn
wird landesweit in einem Stück gerechnet (`web/data/teile/`). Jede Linie gehört ganz zu einer
Teilregion. Die Aufteilung ist eingefroren (`config/teilregionen_linien.json`); neue Linien teilt
`pipeline/zuteilung.py` bei jedem Lauf der Teilregion zu, mit der sie am meisten Strecke teilen.
Von Hand übersteuern: `regeln` in `config/teilregionen.json`. Neu schneiden: Workflow «Teilregionen
vorschlagen», danach `vorschlag` in `config/teilregionen.json` anpassen und
`config/teilregionen_linien.json` löschen. Übersicht: `web/teilregionen.html`. Einzelne Teile rechnen:
Workflow «Regionen rechnen» mit `teile`, `bahn`, `wallis` usw.

**Abgleich mit dem Fahrplan** – `pipeline/gtfs_check.py` vergleicht jede OSM-Linienvariante
mit dem Schweizer Fahrplan (GTFS von opentransportdata.swiss, neueste Datei über
`pipeline/gtfs_find.py`). Ergebnis je Region: `web/data/<region>/pruefliste.md` (lesbar auf
GitHub) und `pruefliste.json`. Gemeldet werden Haltestellen, die laut Fahrplan bedient werden,
in der OSM-Relation aber fehlen (z. B. Bus 29 Sportweg/Thomasweg), OSM-Halte ohne Halt im
Fahrplan sowie Linien, die nur in OSM oder nur im Fahrplan vorkommen. Die Karte zeigt eine
Zusammenfassung mit Link in der Fusszeile. Ein Fehler beim Fahrplan blockiert die Karte nicht.

**Nachtlinien** – nach Fahrplan (`nachtlinie()` in `pipeline/takt.py`, Feld `nacht` in lines.json): kein Kurs von 7 bis 19 Uhr, aber Kurse in den
Nächten Fr/Sa oder Sa/So, und entweder als Nachtbus geführt (Gattung BN) oder Mo–Fr und So gar nicht unterwegs. Abend- und Frühlinien bleiben beim Tag.
Dazu in der Karte (`web/linienkarte.html`, Funktion `isNight`): Nummer
M1–M999 oder N1–N99, oder Name mit «Moonliner»/«Nachtbus». Hat ein Betreiber Tag- und
Nachtlinien, erscheint er als «… Tag» und «… Nacht».

**Rufbusse** – Kurse mit Gattung RUB oder mit den Hinweisen TX (Taxi) und RR (Reservation nötig) fahren nur auf Bestellung (`auf_bestellung()` in
`pipeline/gtfs_muster.py`). Sie zählen nicht als Kurse; Linien, die nur so fahren, sind eine eigene Gruppe und gestrichelt. Rufangebote in der
Fläche, die nicht in OSM stehen (N34 Davos, 700 Wil), werden nicht gezeichnet (`flaeche()` in `pipeline/fahrplan_linien.py`).

**Bahnersatz** – Ersatzkurse mit Gattung EV werden nicht gezeichnet. Steht ein Ersatz im Fahrplan als gewöhnlicher Bus (RhB 613 Zuoz – Susch, 570),
erkennt ihn `pipeline/bahnersatz.py`: Er hält an Bahnhöfen, und genau an seinen Verkehrstagen fehlt der Zug, der sonst zur fast gleichen Zeit fährt.
Abschnitte, auf denen eine Linie nur so fährt, sind gestrichelt und im Fenster der Linie mit Zeitraum beschriftet (Feld `ersatz` in lines.json).

## Rechnen

**Auf GitHub:** Reiter *Actions* → *Regionen rechnen* → *Run workflow*. Optional
nur bestimmte Teile angeben (z. B. `bern-jura`). Läuft zusätzlich jeden Montag.

**Linienfarben aus offiziellen Plänen:** *Pläne holen* lädt jede Nacht höchstens 20 neue
Pläne je Server aus `config/plaene.json`, liest nur die Linienfarben aus (`config/farben_auto.json`)
und verteilt sie. Die PDF-Dateien werden nicht eingecheckt. Regeln von Hand in `config/farben.json`
gehen vor. Bericht: `web/data/teile/plaene_auto.json`.

**Vollständigkeit:** `pipeline/vollstaendig.py` prüft nach jedem Lauf, ob jede Haltestelle auf der
gezeichneten Linie liegt (`web/data/teile/vollstaendig.txt`).

**Link teilen:** Ausschnitt, ausgeblendete Gruppen, Betreiber und Linien sowie die hervorgehobene Linie stehen
in der Adresse (`#region=…&k=zoom/lat/lon&ohne=night,coach&aus=…`), Aufbau siehe `adresse()` in `linienkarte.html`.

**Linien aus dem Fahrplan:** `pipeline/fahrplan_linien.py` läuft nach `build_network.py`. Fehlt eine Bus- oder Tramlinie in OSM
oder deckt OSM weniger als die Hälfte ihrer Kurse ab, legt es den Verlauf aus dem Fahrplan auf die OSM-Strassen (Anlass: neues
Busnetz Luzern ab 13.12.2026). Ist OSM nachgeführt, gilt wieder OSM. Bericht: `web/data/teile/fahrplan_linien.md`. In
`lines.json` steht unter `verlauf`, woher eine Linie stammt.

**Seilbahnen:** `pipeline/seilbahnen.py` macht aus dem Fahrplan einen eigenen Teil `web/data/teile/seil` (Standseilbahnen,
Luftseilbahnen, Gondeln, Sessellifte), ohne LOOM. Der Verlauf kommt aus OSM (`config/seilachsen.json`, neu erzeugen mit
`--achsen seil.geojson`), sonst eine Gerade.

**Angebot (in der Karte einschaltbar):** `pipeline/gtfs_muster.py` zählt die Kurse je Haltefolge, `pipeline/takt.py` legt sie
auf die Abschnitte (`web/data/teile/<teil>/takt.json`). Fernzüge, die der Fahrplan nur als «ICE» führt, kommen über die Zugnummer zu ihrer Linie
(`config/zugnummern.json`, bei jedem Fahrplanwechsel prüfen). Tagesarten: Mo–Fr, Sa, So, Nacht Fr/Sa und Nacht Sa/So (1.00–4.30 Uhr,
alle Linien, die dann fahren); Saisons: Winter (Januar–März) und Sommer (Mitte August–Anfang Oktober). Bezug ist je
Linie der Tag mit dem drittgrössten Angebot aus rund zehn Wochen, damit Bausperren und Zusatzkurse nicht durchschlagen. Die Strichstärke zeigt die Kurse je Richtung und Stunde von 7 bis 19 Uhr, nachts von 1.00 bis 4.30 Uhr.
`pipeline/nachtzuege.py` ergänzt vorher die Nachtzüge (SN1, N7 …), die es in OSM nicht als Linie gibt.
Alles läuft im Workflow *Fahrplan-Links* mit.

**Grenzgürtel:** `pipeline/guertel.py` (Workflow «Grenzgürtel», wöchentlich) rechnet Linien im Ausland bis rund 20 km von der Grenze;
grössere Städte bis 30 km kommen ganz mit. Gebiet, Fahrpläne und Links stehen in `config/guertel.json`. Je Gürtel entstehen zwei Teile
(`<id>` und `<id>-bahn`) mit eigenem Fahrplan (`muster.json.gz`), den `takt.py` nur dort verwendet. Ein weiterer Gürtel = ein Eintrag.
Busse und Trams, die zu mindestens 95 % in einem Gürtel fahren, kommen nur noch von dort (Regel `ausland` in `config/teilregionen.json`),
grenzüberschreitende Linien und die TPG bleiben im Schweizer Teil.

**Flix:** `pipeline/flix.py` (Workflow «Flix», wöchentlich) nimmt alle Buslinien mit Halt in der Schweiz aus dem Flix-Fahrplan (GTFS Europa)
und legt sie auf die OSM-Strassen, Teil `flix`. Die Flix-Linien aus OSM fallen weg (Regel in `config/teilregionen.json`).

**Fahrtrichtung in Schlaufen:** Der Fahrplan nennt nur die Halte. Wie herum eine Schlaufe gefahren wird, liest
`pipeline/schlaufen.py` aus der Reihenfolge der Wege in den OSM-Linien; `takt.py` setzt danach die Pfeile (`einweg`). Dasselbe gilt überall, wo
Hin- und Rückweg getrennt sind (`pipeline/einrichtung.py`: 602 bei Celerina). Linien aus dem Fahrplan bringen ihre Richtung aus dem gerechneten
Fahrweg mit (Feld `richtung` in lines.json, aus `tf2loom.py`).

**Einseitig bediente Haltestellen:** Fahren Kurse einer Linie in der Gegenrichtung ohne Halt vorbei, steht im Haltesymbol ein Pfeil
(ab Zoom 14,5, wenn alle sichtbaren Linien dort gleich halten) und beim Antippen «hält nur Richtung …» (`einseitig` in takt.json).

**Zusatzlinien:** Linien, die auch im Schweizer Fahrplan fehlen, stehen in `config/zusatzlinien.json` (Halte, Kurse, Farbe, Quelle), z. B. der
Gratis-Ortsbus Zuoz. Den Fahrweg sucht `fahrplan_linien.py` wie bei den andern. Jede Saison prüfen.

**Restanzen in OSM:** `pipeline/osm_restanzen.py` schreibt `web/data/teile/osm_restanzen.md`: Linien, die in OSM stehen, aber keinen Kurs
im Fahrplan haben, mit den Linien, die heute dort fahren. Weggenommen oder umnummeriert wird nur, was nach Prüfung in
`config/osm_restanzen.json` steht.

**Kontrollliste OSM:** `pipeline/osm_relikte.py` schreibt `web/data/teile/osm_relikte.md`: Endstücke, die in OSM gezeichnet sind, auf
denen laut Fahrplan aber nie ein Kurs fährt (Beispiel: 322 Hinterfultigen, Sonnhalde). Gelöscht wird nichts automatisch.

**Klick auf Linie oder Haltestelle:** `pipeline/fahrplan_links.py` (Workflow *Fahrplan-Links*, läuft nach
jedem Rechenlauf) ordnet jeder Linie ihr Fahrplanfeld zu (Datensatz «Fahrplanfeldnummern» von atlas, Ergebnis
`web/data/teile/fahrplanfelder.json`) und jeder Haltestelle den amtlichen Namen aus dem GTFS-Fahrplan
(`web/data/teile/<teil>/halte.json`). Das Abfahrtsplakat auf öv-info.ch lässt sich nicht je Haltestelle
verlinken, darum kopiert die Karte den Namen in die Zwischenablage.

**Lokal** (Linux/macOS, Python 3.13, [uv](https://docs.astral.sh/uv/), cmake, g++):

```bash
# einmalig
git clone --recurse-submodules https://github.com/ad-freiburg/loom.git tools/loom
git -C tools/loom apply ../../patches/loom-topo.patch
cmake -S tools/loom -B tools/loom/build -DCMAKE_BUILD_TYPE=Release
make -C tools/loom/build -j4 topo loom transitmap
git clone https://github.com/EPFL-LASUR/transitforge.git tools/transitforge
(cd tools/transitforge && uv sync --frozen)

# Daten
curl -L -o data/raw/switzerland.osm.pbf https://download.geofabrik.de/europe/switzerland-latest.osm.pbf

# rechnen
uv run --project tools/transitforge python pipeline/build_network.py data/raw/switzerland.osm.pbf data/work/network.pkl
uv run --project tools/transitforge python pipeline/run_regions.py --network data/work/network.pkl \
    --pbf data/raw/switzerland.osm.pbf --loom-bin tools/loom/build --only bern
```

**Test ohne echte Daten:** `bash test/run_test.sh` baut ein kleines synthetisches
Netz und prüft die ganze Kette.

## Karte ansehen

`web/` als statische Seite ausliefern (GitHub Pages oder eckenstein.net). Lokal:
`python -m http.server -d web` und dann <http://localhost:8000/linienkarte.html>.
Direkt per Doppelklick geöffnet kann der Browser `data/` nicht laden; dann
`loom.json` und `lines.json` über «Datei» wählen.

## Bekannte Probleme

- **TransitForge 0.2.0 – erster Weg:** Die Ausrichtung des ersten Wegs einer Linie wird
  nicht geprüft. Ist er in OSM gegen die Fahrtrichtung gezeichnet, löscht die
  Schlaufen-Bereinigung ihn. `build_network.py` korrigiert das vorab. Meldung an die
  Autoren (EPFL-LASUR) offen.
- **TransitForge mit pip:** scheitert an `dataclasses>=0.8`. Mit `uv sync --frozen` klappt es.
- **TransitForge übernimmt `colour` nicht:** `tf2loom.py` liest die Farben selbst aus der PBF.
- **topo braucht Haltestellen an jedem Linienende:** sonst löscht es die Linie («orphan
  line»). `tf2loom.py` zerlegt jede Linie deshalb an ihren Haltestellen; Haltestellen
  mit gleichem Namen werden zusammengelegt.
- **TransitForge liest nur Haltestellen, die in OSM ein Punkt sind.** Als Linie oder Fläche
  gezeichnete Haltekanten ergänzt `build_network.py` (`kanten_einfuegen`). Führt der Weg über
  den letzten Halt der Relation hinaus, setzt `enden_setzen` dort einen Endpunkt.
- **topo verliert Strecke** (behoben mit `patches/loom-topo.patch`): ganze Endabschnitte, wenn der
  Endhalt ein paar Meter daneben eingesetzt
  wird, und Rundfahrten, die zweimal am selben Knoten vorbeikommen.
- **topo braucht gemeinsame Knoten:** Haben aneinanderstossende Abschnitte eigene
  Endknoten, zerfällt der Graph in tausende Teile und topo rechnet quadratisch
  (Bern: über 30 Min. statt 29 s). `tf2loom.py` legt deshalb gleiche Haltestellen
  (gleicher Name, < 10 m, `halt_radius_m`) auf einen Knoten zusammen – nur praktisch
  gleiche Positionen; jede Linie fährt an ihren eigenen Haltepunkt.
- **topo verwirft gleichnamige Haltestellen:** Beim Wiedereinfügen fasst topo alle
  Haltestellen mit gleichem Namen im ganzen Graphen zusammen und fügt je Name höchstens 3
  wieder ein; Linien ohne Haltestelle am Ende werden zurückgeschnitten. `tf2loom.py`
  benennt Haltestellen für topo darum eindeutig («Name#Knoten»), `run_regions.py`
  entfernt das Kennzeichen nach loom wieder.
- **Grosse Bahnhöfe:** Jede Zugsrelation fährt über ihr eigenes Perrongleis; topo legt
  die weit auseinanderliegenden Gleise nicht zusammen (Schleifen in Bern). Darum
  «logischer Fahrweg» (`bahnhof_logisch`): je Bahnhof Mittelpunkt und Radius aus den
  Haltepositionen, innerhalb des Kreises fährt jede Bahnlinie gerade durch den Mittelpunkt.
- **Darstellung:** Abschnitte enden kurz vor dem Knoten, durchgehende Linien werden mit
  Bögen verbunden; Ecken des Versatzes sind begrenzt (sonst Stacheln); Linienbreite
  passt sich dem Zoom an. Wo viele Haltestellen dicht beieinander liegen (Bahnhof Bern),
  entstehen noch kleine Knäuel.

## Lizenzen

Daten © OpenStreetMap-Mitwirkende (ODbL). Fahrplan: Quelle opentransportdata.swiss (Quellenangabe ist Pflicht).
Alle Quellen samt Plänen für die Linienfarben: `web/quellen.html`. LOOM und TransitForge stehen unter GPL-3.0
und werden hier nur aufgerufen, nicht mitgeliefert.
