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
l19 = [r for r in d["linien"] if r["linie"] == "19"]
need(len(l19) >= 1 and all(not r["fehlt_in_osm"] and not r["nicht_im_fahrplan"] for r in l19),
     "Bus 19: keine Abweichung (Sonntagskurs über Kornhaus ist kein Fehler)")
tw = [x for r in l19 for x in r.get("teilweise", [])]
need(any(x["name"] == "Bern, Kornhaus" and x["anteil_kurse"] == 0.25 and x["tage"] == "nur So" for x in tw),
     "Bus 19: «Kornhaus» nur Teil der Kurse (25 %), nur So")
need(any(r["linie"] == "77" for r in d["osm_ohne_fahrplan"]), "Bus 77: nur in OSM")
need(any(r["linie"] == "99" for r in d["fahrplan_ohne_osm"]), "Bus 99: nur im Fahrplan")
sys.exit(0 if ok else 1)
