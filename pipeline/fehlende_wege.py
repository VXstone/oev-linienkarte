"""IDs der Wege und Haltestellen, die in den Linien-Relationen stehen, aber nicht im OSM-Auszug Schweiz liegen
(Streckenteile im Ausland). Der Workflow holt sie aus den Auszügen der Nachbarländer.

Aufruf: python pipeline/fehlende_wege.py data/raw/switzerland.osm.pbf fehlend.txt
"""
import sys

import osmium

ARTEN = {"train", "light_rail", "subway", "monorail", "tram", "bus", "trolleybus", "ferry", "railway"}


def main():
    pbf, out = sys.argv[1:3]
    weg, punkt = set(), set()
    for r in osmium.FileProcessor(pbf, osmium.osm.RELATION):
        if r.tags.get("type") == "route" and r.tags.get("route") in ARTEN:
            for m in r.members:
                (weg if m.type == "w" else punkt if m.type == "n" else set()).add(m.ref)
    alle = len(weg), len(punkt)
    for menge, art in ((weg, osmium.osm.WAY), (punkt, osmium.osm.NODE)):
        for o in osmium.FileProcessor(pbf, art).with_filter(osmium.filter.IdFilter(menge)):
            gefunden.add((art, o.id))
    weg = {i for i in weg if (osmium.osm.WAY, i) not in gefunden}
    punkt = {i for i in punkt if (osmium.osm.NODE, i) not in gefunden}
    with open(out, "w") as f:
        f.writelines(f"w{i}\n" for i in sorted(weg))
        f.writelines(f"n{i}\n" for i in sorted(punkt))
    print(f"Im Auszug fehlen {len(weg)} von {alle[0]} Wegen und {len(punkt)} von {alle[1]} Haltestellen")


gefunden = set()

if __name__ == "__main__":
    main()
