"""Endstücke von OSM-Linien, auf denen laut Fahrplan nie ein Kurs fährt -> Kontrollliste zum Nachführen in OSM.

Aufruf (nach takt.py): python pipeline/osm_relikte.py [--teile web/data/teile]
Es wird nichts gelöscht: Ausflugskurse ausserhalb der Bezugswochen und Fehler bei der Zuordnung sehen gleich aus.
"""
import argparse
import collections
import json
import math
import pathlib

MIN_M = 150


def m(a, b):
    return math.hypot((a[0] - b[0]) * 76000, (a[1] - b[1]) * 111000)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--teile", default="web/data/teile")
    base = pathlib.Path(ap.parse_args().teile)
    liste = []
    for t in sorted(base.glob("*/takt.json")):
        if t.parent.name in ("seil", "fernbus", "flix") or t.parent.name.endswith("bahn"):
            continue
        L = json.load(open(t.parent / "lines.json", encoding="utf-8"))
        T = json.load(open(t))
        F = json.load(open(t.parent / "loom.json", encoding="utf-8"))["features"]
        N = {f["properties"]["id"]: f["properties"] for f in F if f["geometry"]["type"] == "Point"}
        E = [f for f in F if f["geometry"]["type"] == "LineString" and f["properties"].get("lines")]
        if T["n"] != len(E):
            continue
        je = collections.defaultdict(list)
        for n, (f, k) in enumerate(zip(E, T["kanten"])):
            ruf = T.get("ruf", {}).get(str(n), ())                  # Kurse auf Bestellung: auch bedient
            c, p = f["geometry"]["coordinates"], f["properties"]
            for x, i in zip(p["lines"], k):
                je[x["id"]].append((p["from"], p["to"], sum(m(a, b) for a, b in zip(c, c[1:])), x["id"] in ruf or i >= 0 and any(T["profile"][i])))
        for i, es in je.items():
            if not any(e[3] for e in es) or L[i].get("verlauf") != "OSM":
                continue
            bedient = {v for e in es if e[3] for v in e[:2]}
            nach = collections.defaultdict(list)
            for k, e in enumerate(es):
                if not e[3]:
                    nach[e[0]].append(k)
                    nach[e[1]].append(k)
            weg = set()
            for k, e in enumerate(es):
                if e[3] or k in weg:
                    continue
                offen, stueck = [k], []
                weg.add(k)
                while offen:
                    q = offen.pop()
                    stueck.append(q)
                    for v in es[q][:2]:
                        for w in () if v in bedient else nach[v]:
                            if w not in weg:
                                weg.add(w)
                                offen.append(w)
                knoten = {v for q in stueck for v in es[q][:2]}
                halte = sorted({N[v]["station_label"] for v in knoten - bedient if N[v].get("station_label") and i not in (N[v].get("not_serving") or [])})
                laenge = sum(es[q][2] for q in stueck)
                if len(knoten & bedient) == 1 and halte and laenge >= MIN_M:
                    ab = N[next(iter(knoten & bedient))].get("station_label") or "Verzweigung"
                    liste.append((L[i]["betreiber"], L[i]["label"], ab, halte, laenge, L[i]["relationen"]))
    z = ["# Endstücke in OSM ohne Kurs im Fahrplan", "",
         "Automatisch erzeugt von `pipeline/osm_relikte.py`. Die Linie ist in OSM länger gezeichnet, als sie laut Fahrplan fährt. Mögliche Gründe:",
         "Relikt in OSM, Ausflugskurs ausserhalb der Bezugswochen oder Haltestelle nicht zugeordnet. Darum vor dem Ändern prüfen.", "",
         "| Betreiber | Linie | Ab | Halte ohne Kurs | Länge | OSM |", "|---|---|---|---|---|---|"]
    for wer, nr, ab, halte, l, rel in sorted(liste, key=lambda x: (x[0], x[1], x[2], x[4])):
        z.append(f"| {wer} | {nr} | {ab} | {', '.join(halte[:6])}{' …' if len(halte) > 6 else ''} | {l / 1000:.1f} km | "
                 + ", ".join(f"[{r}](https://www.openstreetmap.org/relation/{r})" for r in rel[:4]) + " |")
    (base / "osm_relikte.md").write_text("\n".join(z) + "\n", encoding="utf-8")
    print(f"Endstücke in OSM ohne Kurs: {len(liste)}")


if __name__ == "__main__":
    main()
