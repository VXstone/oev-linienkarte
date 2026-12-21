"""Grösse des Netzes: Linienvarianten und Haltestellen je Verkehrsmittel, ganze Schweiz und je Region.
Dient zur Abschätzung, wie aufwendig eine grössere Region (bis ganze Schweiz) wird."""
import json, sys
from collections import Counter
from transitforge import TransitRouteNetwork

net = TransitRouteNetwork.load(sys.argv[1])
regs = json.load(open(sys.argv[2], encoding="utf-8"))["regionen"]
CH = [45.8, 5.95, 47.81, 10.5]
modes = {"train": "Bahn", "light_rail": "Tram", "tram": "Tram", "subway": "Metro", "bus": "Bus",
         "trolleybus": "Bus", "ferry": "Schiff", "monorail": "Metro"}


def stat(b):
    s, w, n, e = b
    c, refs, stops = Counter(), set(), set()
    for r in net.routes.values():
        m = modes.get(r.route_type)
        if not m:
            continue
        st = [x for x in (r.stops or []) if s <= x.lat <= n and w <= x.lon <= e]
        if len(st) < 2:
            continue
        c[m] += 1
        refs.add((m, r.ref, r.operator))
        stops.update((round(x.lat, 4), round(x.lon, 4)) for x in st)
    return c, len(refs), len(stops)


for name, b in [("Schweiz", CH)] + [(r["name"], r["bbox"]) for r in regs]:
    c, nl, ns = stat(b)
    print(f"NETZ {name}: {sum(c.values())} Varianten, ~{nl} Linien, {ns} Haltepunkte | {dict(c)}")
