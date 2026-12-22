"""Kette über Teilregionen: jede Linie genau einmal, Bahn getrennt, Suchliste vollständig."""
import json
import pathlib
import sys

b = pathlib.Path(sys.argv[1])
ix = json.load(open(b / "index.json"))
su = json.load(open(b / "suche.json"))
fehler = 0


def need(ok, text):
    global fehler
    print(("OK   " if ok else "FEHLT ") + text)
    fehler += not ok


L = {t["id"]: json.load(open(b / t["id"] / "lines.json")) for t in ix["teile"]}
modes = lambda t: {v["mode"] for v in L[t].values()}
need(modes("bahn") == {"train"} and not (modes("stadt") | modes("land")) & {"train", "metro"}, "Bahn landesweit in eigenem Teil, sonst nur Strasse")
need({v["label"] for v in L["stadt"].values()} >= {"9", "10", "12", "19"} and {v["label"] for v in L["land"].values()} == {"77", "83", "84", "85", "86", "88"}, "Linien nach Zuteilung auf die Teile verteilt")
ids = [i for v in L.values() for i in v]
need(len(ids) == len(set(ids)) and sorted(ids) == sorted(x["id"] for x in su), "jede Linie genau einmal, alle in der Suchliste")
need(all(t["kacheln"] for t in ix["teile"] if t["linien"]), "Kacheln für das Laden je Ausschnitt vorhanden")
sys.exit(1 if fehler else 0)
