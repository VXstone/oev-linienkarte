"""Linien aus OSM ohne einen einzigen Kurs im Fahrplan -> web/data/teile/osm_restanzen.md, Arbeitsliste zum Nachführen in OSM.

Aufruf (nach takt.py): python pipeline/osm_restanzen.py data/work/muster.json.gz [--teile web/data/teile]
Zu jeder Linie sucht das Skript etwas Ähnliches im Fahrplan: dieselbe Nummer am selben Ort oder andere Linien auf derselben Strecke.
Weggenommen wird nur, was nach Prüfung in config/osm_restanzen.json steht (tf2loom.py); dort stehen auch neue Nummern alter Linien.
"""
import argparse
import collections
import gzip
import json
import math
import pathlib
import re

from takt import FANG, art, m, nummer

GRUPPEN = {
    "strecke": ("Vermutliche Restanzen: Auf der Strecke fahren heute andere Linien", "Die Nummer kommt hier im Fahrplan nicht vor, die Halte bedient eine andere Linie. Wahrscheinlich umbenannt, ersetzt oder doppelt erfasst."),
    "leer": ("Kein Kurs auf der Strecke", "Weder die Nummer noch eine andere Linie bedient diese Halte. Aufgehoben, oder Museumsbahn, Ausflugs- und Ersatzverkehr, der im Fahrplan fehlt."),
    "anders": ("Schiffe, Stand- und Zahnradbahnen", "Der Fahrplan führt sie meist nur unter der Nummer des Fahrplanfelds. Selten eine Restanz, eher eine Lücke in unserer Zuordnung."),
    "nummer": ("Nummer vorhanden, Zuordnung unklar", "Die Nummer fährt in dieser Gegend, passt aber nicht auf den Verlauf in OSM. Geänderte Strecke in OSM oder Lücke in unserer Zuordnung."),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("muster")
    ap.add_argument("--teile", default="web/data/teile")
    a = ap.parse_args()
    base = pathlib.Path(a.teile)
    M = json.load(gzip.open(a.muster, "rt", encoding="utf-8"))
    H, raster = M["halte"], collections.defaultdict(list)
    zelle = lambda p: (math.floor(p[0] / .008), math.floor(p[1] / .006))
    faehrt = collections.defaultdict(set)                       # Halt -> {(Art, Nummer, Betreiber)}
    for nr, mo, wer, desc, _, folge, w in M["muster"]:
        for h in folge if any(w) else ():
            faehrt[h].add((mo, nr, wer))
    for h in faehrt:
        raster[zelle((H[h][2], H[h][1]))].append(h)
    liste, zahl = collections.defaultdict(list), collections.Counter()
    for t in sorted(base.glob("*/takt.json")):
        d = t.parent
        # Teile mit eigenem Fahrplan (Ausland, Flix) und Seilbahnen aus dem Fahrplan sind hier nicht gemeint
        if d.name in ("seil", "fernbus", "flix") or (d / "muster.json.gz").exists():
            continue
        L, T = json.load(open(d / "lines.json", encoding="utf-8")), json.load(open(t))
        F = json.load(open(d / "loom.json", encoding="utf-8"))["features"]
        E = [f["properties"] for f in F if f["geometry"]["type"] == "LineString" and f["properties"].get("lines")]
        if T["n"] != len(E):
            continue
        N = {f["properties"]["id"]: f for f in F if f["geometry"]["type"] == "Point"}
        mit, halte = set(), collections.defaultdict(set)
        for p, k in zip(E, T["kanten"]):
            for x, i in zip(p["lines"], k):
                if i >= 0 and any(T["profile"][i]):
                    mit.add(x["id"])
                halte[x["id"]].update(v for v in (p["from"], p["to"]) if N[v]["properties"].get("station_label")
                                      and x["id"] not in (N[v]["properties"].get("not_serving") or ()))
        mit.update(x for z in T.get("ruf", {}).values() for x in z)      # fährt auf Bestellung
        for i, l in L.items():
            if i in mit or l.get("verlauf") != "OSM" or not halte[i]:
                continue
            mo, je, nah_alle = art(l["mode"]), collections.Counter(), {}
            for v in halte[i]:
                p = N[v]["geometry"]["coordinates"]
                x, y = zelle(p)
                nah = {z for dx in (-1, 0, 1) for dy in (-1, 0, 1) for h in raster[x + dx, y + dy] if m((H[h][2], H[h][1]), p) < FANG.get(mo, 250) for z in faehrt[h]}
                nah_alle[v] = nah
                je.update(z for z in nah if z[0] == mo or mo in ("bus", "tram") and z[0] in ("bus", "tram"))
                zahl[i, "da"] += bool(nah)
            if not zahl[i, "da"]:                                # ganz ausserhalb des Schweizer Fahrplans
                continue
            nr, n = nummer(re.sub(r"^31\.", "", l["label"])), len(halte[i])       # Postauto Berner Oberland: OSM 31.151, Fahrplan 151
            gleich = [z for z in je if nummer(z[1]) == nr and (je[z] > 1 or mo == "train")]
            andere = collections.Counter()
            for z, c in je.items():
                andere[z[1]] = max(andere[z[1]], c)
            andere = [(k, c) for k, c in andere.most_common(4) if c >= max(2, .6 * n)]
            schmal = all(any(z[0] in ("funi", "seil") for z in nah_alle[v]) for v in halte[i])
            g = "anders" if mo == "ferry" or mo == "train" and schmal else "nummer" if gleich else "strecke" if andere else "leer"
            enden = [e[2] for e in l.get("enden") or [] if e[2]]
            liste[g].append((l["betreiber"], l["label"], " – ".join(dict.fromkeys(enden[:2])) or " ".join(l["namen"][:1]), d.name,
                             ", ".join(f"{k} ({c}/{n})" for k, c in andere), l["relationen"]))
    osm = lambda rel: ", ".join(f"[{r}](https://www.openstreetmap.org/relation/{r})" for r in rel[:4])
    fest = json.load(open("config/osm_restanzen.json", encoding="utf-8"))
    z = ["# Vermutliche Restanzen in OSM", "",
         "Automatisch erzeugt von `pipeline/osm_restanzen.py`: Linien, die in OSM stehen, aber in den Bezugswochen (Winter und Sommer) keinen Kurs haben.",
         "Vor dem Ändern in OSM einzeln prüfen. Endstücke von Linien, die sonst fahren: [osm_relikte.md](osm_relikte.md).", "",
         "## Geprüft und von der Karte genommen", "", "| Linie | Grund | OSM |", "|---|---|---|"]
    z += [f"| {x['linie']} | {x['grund']} | {osm(x['relationen'])} |" for x in fest["weg"]]
    z += ["", "## Alte Nummer, auf der Karte mit neuer Nummer", "", "| In OSM | Heute | Grund | OSM |", "|---|---|---|---|"]
    z += [f"| {x['linie']} | {x['neu']} | {x['grund']} | {osm(x['relationen'])} |" for x in fest["neue_nummer"]]
    for g, (titel, text) in GRUPPEN.items():
        z += ["", f"## {titel} ({len(liste[g])})", "", text, "", "| Betreiber | Linie | Strecke | Teil | Fahrplan auf denselben Halten | OSM |", "|---|---|---|---|---|---|"]
        z += [f"| {b} | {n} | {s} | {t} | {f} | {osm(r)} |" for b, n, s, t, f, r in sorted(liste[g], key=lambda x: (x[0], x[1], x[2]))]
    (base / "osm_restanzen.md").write_text("\n".join(z) + "\n", encoding="utf-8")
    print("Linien aus OSM ohne Kurs:", {g: len(v) for g, v in liste.items()})


if __name__ == "__main__":
    main()
