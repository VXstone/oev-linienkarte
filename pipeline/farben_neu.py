"""Nur die Farben neu verteilen, ohne LOOM neu zu rechnen (Sekunden statt 40 Minuten).

Wendet config/farben.json auf alle vorhandenen web/data/**/lines.json an, führt teile/suche.json nach und
schreibt teile/farben.json: welche Pläne eingelesen sind und welche Linien noch keine Planfarbe haben
(Seite web/farben.html). run_regions.py ruft das am Ende jedes Laufs auf.

  python pipeline/farben_neu.py [--farben config/farben.json] [--data web/data]
"""
import argparse
import collections
import datetime as dt
import json
import pathlib
import sys
import types

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import tf2loom  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]


def anwenden(lines, rules, haus, mitten):
    plan = {r["name"] for r in rules}
    n = 0
    for i, L in lines.items():
        osm = L.get("osm_farbe") or (L["color"] if L["farbquelle"] == "OSM" else None)
        mitte = L.get("mitte") or mitten.get(i)
        if not mitte or L["mode"] in ("funi", "seil") or i.startswith("nacht_") or L.get("farbe_fest"):   # feste Farbe, siehe seilbahnen.py und nachtzuege.py
            continue
        r = types.SimpleNamespace(route_type=L.get("route") or L["mode"], ref=L["label"], network=L.get("network"),
                                  operator=(L.get("betreiber_osm") or [""])[0], name=(L.get("namen") or [""])[0])
        col, src = tf2loom.farbe_bestimmen(rules, haus, r, L["mode"], mitte, L["betreiber"], osm, i)
        if src not in plan and L["farbquelle"] in plan and "osm_farbe" not in L:
            continue   # ältere Daten: Planfarbe behalten, OSM-Farbe ist nicht gespeichert
        n += (col, src) != (L["color"], L["farbquelle"])
        L["color"], L["farbquelle"] = col, src
    return n


def alles(farben, data):
    rules, haus = tf2loom.load_rules(farben), tf2loom.load_betreiberfarben(farben)
    data = pathlib.Path(data)
    sp = data / "teile/suche.json"
    suche = json.load(open(sp, encoding="utf-8")) if sp.exists() else []
    mitten = {x["id"]: [(x["bb"][0] + x["bb"][2]) / 2, (x["bb"][1] + x["bb"][3]) / 2] for x in suche}
    alle, geaendert = {}, 0
    for f in sorted(data.glob("**/lines.json")):
        lines = json.load(open(f, encoding="utf-8"))
        k = anwenden(lines, rules, haus, mitten)
        geaendert += k
        if k:
            json.dump(lines, open(f, "w", encoding="utf-8"), ensure_ascii=False)
        if f.parent.parent.name == "teile":
            alle.update({i: (f.parent.name, L) for i, L in lines.items()})
    if not suche:
        return geaendert
    for x in suche:
        if x["id"] in alle:
            x["c"] = alle[x["id"]][1]["color"]
    json.dump(suche, open(sp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    # Liste der offenen Linien
    plan = {r["name"] for r in rules}
    pl = collections.Counter(L["farbquelle"] for _, L in alle.values() if L["farbquelle"] in plan)
    offen, zahl = collections.defaultdict(lambda: {"osm": [], "haus": [], "grau": []}), collections.Counter()
    farbe = {}
    for t, L in alle.values():
        q = L["farbquelle"]
        art = "plan" if q in plan else {"OSM": "osm", "Hausfarbe": "haus"}.get(q, "grau")
        zahl[art] += 1
        if art != "plan":
            k = (t, L["betreiber"], L["mode"])
            offen[k][art].append(L["label"])
            if art == "haus":
                farbe[k] = L["color"]
    num = lambda s: (int("".join(c for c in s if c.isdigit())[:6] or 10 ** 6), s)
    json.dump({"stand": dt.date.today().isoformat(), "zahl": zahl, "plaene": [{"name": r["name"], "linien": pl[r["name"]], "url": r.get("url"), "plan": r.get("_plan")} for r in rules],
               "offen": [{"t": k[0], "b": k[1], "m": k[2], **({"farbe": farbe[k]} if k in farbe else {}),
                          **{a: sorted(set(v), key=num) for a, v in o.items() if v}} for k, o in sorted(offen.items())]},
              open(data / "teile/farben.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"Farben: {geaendert} geändert; {dict(zahl)}", file=sys.stderr)
    return geaendert


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--farben", default=str(ROOT / "config/farben.json"))
    ap.add_argument("--data", default=str(ROOT / "web/data"))
    a = ap.parse_args()
    alles(a.farben, a.data)
