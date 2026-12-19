# ÖV-Linienkarte – Projektplan

Stand: 17.12.2026

## Ziel

Eine interaktive Karte, auf der Bus-, Tram- und Bahnlinien einzeln ein- und
ausgeblendet werden können, in ihren Linienfarben, und auf gemeinsamen Strecken
nebeneinander in einer Reihenfolge mit möglichst wenigen Kreuzungen (wie LOOM,
loom.cs.uni-freiburg.de, aber interaktiv). Später auf eckenstein.net, mit einem
Knopf «Region berechnen» für Gegenden, die noch nicht gerechnet sind.

## Was es schon gibt

| Stück | Stand |
|---|---|
| `web/live-bern.html` | Bern, live über Overpass, Farben aus den Plänen Libero/Bernmobil und S-Bahn Bern; ohne Versatz |
| `web/live-welt.html` | weltweit, lädt je Ausschnitt live; Farben aus OSM; «alle/keine» je Betreiber, eigene Farben; ohne Versatz |
| Kette TransitForge → tf2loom → topo → loom | mit synthetischem Testnetz geprüft (`test/run_test.sh`) |
| `web/linienkarte.html` | Prototyp: zeichnet LOOM-Ausgabe versetzt, Ein-/Ausblenden schiebt Bündel zusammen; Reihenfolge stimmt mit LOOMs eigener Darstellung überein |
| Workflow `regionen-rechnen.yml` | geschrieben, noch nie auf GitHub gelaufen |

## Schritte

| # | Schritt | Ergebnis | Chats (Schätzung) |
|---|---|---|---|
| 1 | **Repo anlegen**, Gerüst hochladen, Workflow für `bern` laufen lassen | erste echte `web/data/bern/loom.json` | 1 |
| 2 | **Pilot Bern prüfen**: Datenqualität (fehlende Haltestellen, Linienenden, Busse über Bahnhofplatz), Parameter `topo_d`, Solver | Bern sieht plausibel aus | 1–2 |
| 3 | **Zeichnen verbessern**: Bögen an Knoten (wie transitmap), Breite je Zoom, Haltestellen-Namen, Farben/«alle-keine»/eigene Farben aus der Weltkarte übernehmen | Karte zum Zeigen | 1 |
| 4 | **Ganze Schweiz** als eine Region probieren (Laufzeit, Speicher); sonst Regionen mit Schnitt an dünnen Stellen und Überlappung | Schweiz abgedeckt | 1–2 |
| 5 | **eckenstein.net**: `web/` ausliefern; Knopf «Region berechnen» über kleines PHP-Skript, das den Workflow startet (GitHub-Schlüssel bleibt auf dem Server); ausserhalb gerechneter Regionen Live-Ansicht ohne Versatz | öffentlich | 1–2 |

## Entscheide

- Reihenfolge der Linien rechnet **LOOM im Voraus**; Ein-/Ausblenden passiert im
  Browser ohne neue Berechnung (Teilmenge einer guten Reihenfolge erzeugt keine
  neuen Kreuzungen).
- Rechnen auf **GitHub Actions**, Ergebnis wird ins Repo eingecheckt (Muster wie bei
  topo-daten). So kann Claude die Ergebnisse direkt lesen.
- Daten aus dem **Geofabrik-Auszug** Schweiz statt Overpass (Overpass ist schon für
  die Live-Karte am Anschlag).
- **TransitForge** (EPFL-LASUR) für saubere Linienverläufe; eigene Umwandlung ins
  LOOM-Format.
- Linien werden an **Haltestellen** zerlegt (topo braucht das); Haltestellen mit
  gleichem Namen fallen zusammen.
- Feste Farben aus offiziellen Plänen in `config/farben.json`, sonst OSM-`colour`,
  sonst grau.

## Offene Fragen

- **Regionsgrenzen** (z. B. Bern–Lyss–Biel): zuerst ganze Schweiz in einem Durchgang
  probieren; falls nötig, an dünnen Stellen schneiden und mit Überlappung rechnen.
- **Sehr dichte Bündel** (Bahnhofplatz Bern, 15+ Linien): Obergrenze für die Breite,
  Busse schmaler, ab gewisser Dichte bündeln?
- **Takt als Strichstärke**: Kurse pro Stunde aus HRDF/GTFS (Erfahrung aus NGE-fahrplan).
- **Haltestellen-Namen und -Kürzel**: aus dem SBB-Datensatz «haltestelle-haltekante».
- Linien, die in OSM unvollständig sind: als Liste ausgeben (wie «OSM-Lücken als
  Ortswissen» bei der Topo Karte) statt geometrisch flicken.

## Wiederverwendbar aus anderen Projekten

- **topo-daten**: Muster «Daten holen und rechnen in GitHub Actions, Ergebnis einchecken».
- **NGE-fahrplan / fahrplan-verstehen**: HRDF-Verarbeitung, Datensatz
  haltestelle-haltekante (Kürzel, Koordinaten) → Haltestellen-Namen, Abgleich mit
  Fahrplan, Takt.
- **eckenstein.net**: Hosting bei ORC mit PHP (läuft schon für den Sanierungsplaner)
  → Knopf «Region berechnen» ohne zusätzlichen Dienst.
- **Topo Karte**: zu jedem gezeichneten Element die OSM-ID mitführen; keine Sonderregeln
  stapeln, Reihenfolge konsequent LOOM überlassen.

## Bekannte Probleme

Siehe README, Abschnitt «Bekannte Probleme». Wichtigstes: Fehler in TransitForge 0.2.0
beim ersten Weg einer Linie – wird in `build_network.py` korrigiert, Meldung an die
Autoren als Entwurf in `docs/transitforge-issue.md`.
