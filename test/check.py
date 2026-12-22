"""Prüft das Ergebnis des synthetischen Testnetzes."""
import json, sys
d = json.load(open(sys.argv[1]))
fs = d["features"]
nm = {f["properties"]["id"]: f["properties"].get("station_label") for f in fs if f["geometry"]["type"] == "Point"}
E = [f["properties"] for f in fs if f["geometry"]["type"] == "LineString"]
ok = True
def need(c, msg):
    global ok
    print(("OK   " if c else "FEHLT ") + msg); ok &= c
trunk = [e for e in E if {nm[e["from"]], nm[e["to"]]} == {"Bahnhof", "Bärenplatz"}]
need(len(trunk) == 1, "ein Stammabschnitt Bahnhof–Bärenplatz")
if trunk:
    e = trunk[0]; order = [l["label"] for l in e["lines"]]
    if nm[e["from"]] == "Bärenplatz": order = order[::-1]
    need(sorted(order) == ["10", "12", "19", "77", "9"], f"alle fünf Linien auf dem Stamm: {order}")
    # Richtung Bahnhof->Bärenplatz (Osten): Position 0 = rechts = Süden.
    # 10 kommt von Süden, 19 von Norden -> 10 vor 19
    need(order.index("10") < order.index("19"), "Linie 10 südlich von 19 (keine unnötige Kreuzung am Bahnhof)")
need(any({nm[e["from"]], nm[e["to"]]} == {"Bärenplatz", "Zytglogge"} for e in E), "Abschnitt Bärenplatz–Zytglogge")
need(not any("Wankdorf" in (nm[e["from"]], nm[e["to"]]) for e in E), "Ast Wankdorf ausserhalb der Region weggeschnitten")
RAIL = {"S1", "S2"}
mixed = [e for e in E if {l["label"] for l in e["lines"]} & RAIL and {l["label"] for l in e["lines"]} - RAIL]
need(not mixed, "kein Abschnitt mit S-Bahn und Bus zusammen (Kreuzung nicht zusammengelegt)")
need(any(any(l["label"] == "S1" for l in e["lines"]) for e in E), "S-Bahn S1 ist vorhanden")
both = [e for e in E if {"S1", "S2"} <= {l["label"] for l in e["lines"]}
        and "Bern Fischermätteli" in (nm.get(e["from"]), nm.get(e["to"]))]
need(bool(both), "S1 und S2 (verschiedene Perrongleise) teilen sich den Fahrweg ab dem Bahnhof (logischer Fahrweg)")
# Linie 88 kreuzt sich selbst: ein zusammenhängendes Stück von Haltestelle zu Haltestelle, volle Länge
import math
e88 = [f for f in fs if f["geometry"]["type"] == "LineString" and any(l["label"] == "88" for l in f["properties"]["lines"])]
par = {}
def wurzel(a):
    while par.setdefault(a, a) != a: a = par[a]
    return a
for f in e88: par[wurzel(f["properties"]["from"])] = wurzel(f["properties"]["to"])
lang = sum(math.hypot((b[0]-a[0])*76, (b[1]-a[1])*111) for f in e88 for a, b in zip(f["geometry"]["coordinates"], f["geometry"]["coordinates"][1:]))
need(e88 and len({wurzel(a) for a in par}) == 1 and {"Schlaufe West", "Schlaufe Ost"} <= {nm.get(a) for a in par},
     "Linie 88 (kreuzt sich selbst) ist ein zusammenhängendes Stück")
need(0.8 < lang < 1.15, f"Linie 88 in voller Länge ({lang:.2f} km, Soll 1,05)")
def von(nr):
    e = [f for f in fs if f["geometry"]["type"] == "LineString" and any(l["label"] == nr for l in f["properties"]["lines"])]
    km = sum(math.hypot((b[0]-a[0])*76, (b[1]-a[1])*111) for f in e for a, b in zip(f["geometry"]["coordinates"], f["geometry"]["coordinates"][1:]))
    return {nm.get(f["properties"][k]) for f in e for k in ("from", "to")}, km
h, km = von("86")
need({"Wende Anfang", "Wende Ende"} <= h and 0.33 < km < 0.43, f"Linie 86 (Wende am Ende) bis zur Endstation, einmal gezeichnet ({km:.2f} km, Soll 0,38)")
h, km = von("83")
need({"Lücke A", "Lücke B", "Lücke C", "Lücke D"} <= h and 0.40 < km < 0.52, f"Linie 83: fehlender Weg wird nicht überbrückt ({km:.2f} km, Soll 0,46; {sorted(h)})")
h, km = von("84")
need({"Kante Anfang", "Kante Mitte", "Kante Ende"} <= h and 0.62 < km < 0.75, f"Linie 84: Haltekante als Weg und fehlender Endhalt ({km:.2f} km, Soll 0,68; {sorted(h)})")
h, km = von("85")
need({"Kreisel West", "Kreisel Ost"} <= h and 0.34 < km < 0.44, f"Linie 85: im Kreisel nur ein Bogen ({km:.2f} km, Soll 0,39)")
sys.exit(0 if ok else 1)
