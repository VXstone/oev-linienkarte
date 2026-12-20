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
sys.exit(0 if ok else 1)
