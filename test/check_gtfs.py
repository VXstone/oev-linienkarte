"""Prüft die Prüfliste des synthetischen Testnetzes gegen den Testfahrplan."""
import json, sys
d = json.load(open(sys.argv[1]))
ok = True
def need(c, msg):
    global ok
    print(("OK   " if c else "FEHLT ") + msg); ok &= c
l10 = [r for r in d["linien"] if r["linie"] == "10"]
need(len(l10) == 2 and all(any(f["name"] == "Bern, Kornhaus" for f in r["fehlt_in_osm"]) for r in l10),
     "Bus 10: «Kornhaus» fehlt in OSM, beide Richtungen")
need(any(r["linie"] == "19" and r["status"] == "ok" for r in d["linien"]), "Bus 19: stimmt mit dem Fahrplan überein")
need(any(r["linie"] == "77" for r in d["osm_ohne_fahrplan"]), "Bus 77: nur in OSM")
need(any(r["linie"] == "99" for r in d["fahrplan_ohne_osm"]), "Bus 99: nur im Fahrplan")
sys.exit(0 if ok else 1)
