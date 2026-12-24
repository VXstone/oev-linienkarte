"""Linien den eingefrorenen Teilregionen zuteilen (config/teilregionen.json).

Bekannte Linien bleiben, wo sie sind. Neue Linien kommen zur Teilregion, mit der sie am meisten
Strecke teilen (ohne gemeinsame Strecke: zur nächstgelegenen); seltene Linien über weite Strecken
(Flixbus u. ä.) in den Teil «Fernbusse». Regeln aus der Konfiguration gehen immer vor.

Wiedererkannt wird eine Linie an Verkehrsmittel, Betreiber, Nummer und ungefährer Lage. Die Lage
braucht es, weil dieselbe Nummer mehrfach vorkommt (Postauto 631 Köniz und 631 St. Moritz).

Aufruf:
  python pipeline/zuteilung.py data/work/network.pkl --betreiber config/betreiber.json \\
      --config config/teilregionen.json --linien config/teilregionen_linien.json \\
      --teile data/work/teile --out web/data/teilregionen [--vorschlag web/data/teilregionen/vorschlag.json]
"""
import argparse
import collections
import datetime as dt
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from teilregionen import ZELLE, linien_sammeln  # noqa: E402

GLEICHE_LAGE = 0.3    # Grad: so weit darf der Schwerpunkt einer bekannten Linie wandern
FERN_KM = 70          # seltene Linien mit grösserer Ausdehnung -> Fernbusse


def basis(lid):
    return lid.split("~")[0]


def lage(zellen):
    ys, xs = [c[0] for c in zellen], [c[1] for c in zellen]
    return (round((sum(ys) / len(ys) + .5) * ZELLE[0], 3), round((sum(xs) / len(xs) + .5) * ZELLE[1], 3))


def ausdehnung_km(zellen):
    ys, xs = [c[0] for c in zellen], [c[1] for c in zellen]
    return max((max(ys) - min(ys)) * ZELLE[0] * 111, (max(xs) - min(xs)) * ZELLE[1] * 76)


def abstand(a, b):
    return ((a[0] - b[0]) ** 2 + ((a[1] - b[1]) * .68) ** 2) ** .5


def nach_regel(L, regeln):
    for r in regeln:
        if r.get("betreiber") and not re.search(r["betreiber"], L["betreiber"], re.I):
            continue
        if r.get("linienname") and not any(re.search(r["linienname"], x, re.I) for x in L["namen"]):
            continue
        if r.get("nummern") and L["ref"] not in r["nummern"]:
            continue
        if r.get("ausser_betreiber") and re.search(r["ausser_betreiber"], L["betreiber"], re.I):
            continue
        if r.get("ausland"):
            import grenze
            z = [grenze.guertel((x + .5) * ZELLE[1], (y + .5) * ZELLE[0]) is not None for y, x in L["zellen"]]
            if L["mode"] not in ("bus", "tram") or sum(z) < r["ausland"] * len(z):
                continue
        if r.get("gebiet"):
            s, w, n, e = r["gebiet"]
            drin = sum(1 for y, x in L["zellen"] if s <= y * ZELLE[0] <= n and w <= x * ZELLE[1] <= e)
            if drin < r.get("anteil", 0.8) * len(L["zellen"]):
                continue
        return r["region"]
    return None


def zuteilen(lines, conf, bekannt):
    """-> (zuteilung {id: region}, neu [ids]). bekannt: {basis: [[region, lat, lon, selten], ...]}"""
    fern = next((r["id"] for r in conf["regionen"] if r.get("fern")), None)
    zu, neu = {}, []
    gruppen = collections.defaultdict(list)
    for lid in lines:
        gruppen[basis(lid)].append(lid)
    # 1) Regeln und bekannte Linien (nächste Paare zuerst, jeder Eintrag nur einmal)
    for b, ids in gruppen.items():
        eintraege = bekannt.get(b, [])
        paare = sorted((abstand(lage(lines[i]["zellen"]), e[1:3]), i, k) for i in ids for k, e in enumerate(eintraege))
        weg = set()
        for d, i, k in paare:
            if d <= GLEICHE_LAGE and i not in zu and k not in weg:
                zu[i] = eintraege[k][0]
                lines[i]["selten"] = lines[i]["selten"] or bool(eintraege[k][3])
                weg.add(k)
    for i, L in lines.items():
        r = nach_regel(L, conf.get("regeln", []))
        if r:
            if i not in zu:
                neu.append(i)
            zu[i] = r
    # 2) neue Linien
    besitz = collections.defaultdict(collections.Counter)
    for i, r in zu.items():
        if r != fern:
            for c in lines[i]["zellen"]:
                besitz[c][r] += 1
    mitten = collections.defaultdict(list)
    for i, r in zu.items():
        if r != fern:
            mitten[r].append(lage(lines[i]["zellen"]))
    for i in sorted(set(lines) - set(zu)):
        L = lines[i]
        neu.append(i)
        if fern and L["selten"] and ausdehnung_km(L["zellen"]) > FERN_KM:
            zu[i] = fern
            continue
        cnt = collections.Counter()
        for c in L["zellen"]:
            for r in besitz.get(c, ()):
                cnt[r] += 1
        if cnt:
            zu[i] = max(sorted(cnt), key=lambda r: cnt[r])
        else:   # Teilregion der nächstgelegenen Linie
            m = lage(L["zellen"])
            zu[i] = min(sorted(mitten), key=lambda r: min(abstand(m, x) for x in mitten[r]))
    return zu, neu


def schnitt(lines, zu, fern):
    """gemeinsam befahrene Zellen (Linienpaare) gesamt und zwischen verschiedenen Teilregionen, ohne seltene Linien"""
    idx = collections.defaultdict(list)
    for i, L in lines.items():
        if not L["selten"] and zu[i] != fern:
            for c in L["zellen"]:
                idx[c].append(i)
    gesamt, ab, punkte = 0, collections.Counter(), []
    for c, ids in idx.items():
        n = collections.Counter(zu[i] for i in ids)
        k = len(ids)
        gesamt += k * (k - 1) // 2
        if len(n) > 1:
            rs = sorted(n)
            for x in range(len(rs)):
                for y in range(x + 1, len(rs)):
                    ab[(rs[x], rs[y])] += n[rs[x]] * n[rs[y]]
            punkte.append((c, rs, sorted({lines[i]["ref"] + " " + lines[i]["betreiber"] for i in ids})))
    return gesamt, ab, punkte


def main():
    from shapely.geometry import mapping
    from shapely.ops import unary_union
    from transitforge import TransitRouteNetwork
    import tf2loom

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("network")
    ap.add_argument("--betreiber", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--linien", required=True, help="eingefrorene Zuteilung, wird nachgeführt")
    ap.add_argument("--teile", required=True, help="Ausgabeordner: je Teilregion eine Liste der Linien-IDs")
    ap.add_argument("--out", required=True, help="Ausgabeordner für Bericht und Vorschau")
    ap.add_argument("--vorschlag", help="nur zum Einfrieren: vorschlag.json (gilt, wenn --linien noch fehlt)")
    a = ap.parse_args()

    conf = json.load(open(a.config, encoding="utf-8"))
    lines = linien_sammeln(TransitRouteNetwork.load(a.network), tf2loom.load_aliases(a.betreiber))
    fern = next((r["id"] for r in conf["regionen"] if r.get("fern")), None)
    pf = pathlib.Path(a.linien)
    erstes_mal = not pf.exists()
    if erstes_mal:
        if not a.vorschlag:
            raise SystemExit(f"{pf} fehlt und kein --vorschlag angegeben")
        name = {r["vorschlag"]: r["id"] for r in conf["regionen"] if r.get("vorschlag")}
        bekannt = collections.defaultdict(list)
        for t in json.load(open(a.vorschlag, encoding="utf-8"))["teilregionen"]:
            for kind in ("linien_ids", "selten_ids"):
                for i in t[kind]:
                    if i not in lines:
                        continue
                    sel = kind == "selten_ids"
                    z = lines[i]["zellen"]
                    reg = fern if fern and sel and ausdehnung_km(z) > FERN_KM else name[t["id"]]
                    bekannt[basis(i)].append([reg, *lage(z), int(sel)])
        print(f"Aufteilung aus {a.vorschlag} eingefroren", file=sys.stderr)
    else:
        bekannt = json.load(open(pf, encoding="utf-8"))["linien"]

    gueltig = {r["id"] for r in conf["regionen"]}
    bekannt = {b: [e for e in es if e[0] in gueltig] for b, es in bekannt.items()}
    zu, neu = zuteilen(lines, conf, bekannt)

    # Zuteilung nachführen. Verschwundene Linien bleiben stehen: in OSM sind Relationen manchmal
    # nur vorübergehend kaputt, danach sollen sie wieder am selben Ort landen.
    fort = collections.defaultdict(list)
    for i, r in zu.items():
        fort[basis(i)].append([r, *lage(lines[i]["zellen"]), int(lines[i]["selten"])])
    verschwunden = []
    for b, es in bekannt.items():
        if b not in fort and es:
            fort[b] = es
            verschwunden.append(b)
    zeilen = ",\n".join(f"  {json.dumps(b, ensure_ascii=False)}: {json.dumps(sorted(fort[b]), ensure_ascii=False)}" for b in sorted(fort))
    pf.write_text('{"_info": "Linie: [[Teilregion, Breite, Länge, selten], …] – von pipeline/zuteilung.py nachgeführt",\n"linien": {\n'
                  + zeilen + "\n}}\n", encoding="utf-8")

    # Listen für run_regions.py
    td = pathlib.Path(a.teile)
    td.mkdir(parents=True, exist_ok=True)
    je = collections.defaultdict(list)
    for i, r in zu.items():
        je[r].append(i)
    for r in conf["regionen"]:
        json.dump(sorted(je[r["id"]]), open(td / f"{r['id']}.json", "w", encoding="utf-8"), ensure_ascii=False)

    # Bericht und Warnungen
    gesamt, ab, punkte = schnitt(lines, zu, fern)
    prom = 1000 * sum(ab.values()) / max(1, gesamt)
    g = conf["grenzwerte"]
    warn = [f"{r['name']}: {len(je[r['id']])} Linien (Grenze {g['max_linien']})" for r in conf["regionen"]
            if not r.get("fern") and sum(not lines[i]["selten"] for i in je[r["id"]]) > g["max_linien"]]
    if prom > g["max_schnitt_promille"]:
        warn.append(f"geschnittene gemeinsame Strecke {prom:.1f} ‰ (Grenze {g['max_schnitt_promille']} ‰)")
    feats = []
    regs = []
    for r in conf["regionen"]:
        ids = je[r["id"]]
        haupt = [i for i in ids if not lines[i]["selten"]]
        regs.append({"id": r["id"], "name": r["name"], "linien": len(haupt), "selten": len(ids) - len(haupt), "fern": bool(r.get("fern"))})
        if haupt and not r.get("fern"):
            hull = unary_union([gg.buffer(0.01) for i in haupt for gg in lines[i]["geoms"]]).simplify(0.005)
            feats.append({"type": "Feature", "geometry": mapping(hull), "properties": {
                "id": r["id"], "name": r["name"], "linien": len(haupt), "selten": len(ids) - len(haupt),
                "betreiber": [b for b, _ in collections.Counter(lines[i]["betreiber"] for i in haupt).most_common(6)]}})
    for c, rs, ls in punkte:
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round((c[1] + .5) * ZELLE[1], 5), round((c[0] + .5) * ZELLE[0], 5)]},
                      "properties": {"schnitt": rs, "linien": ls}})
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    json.dump({"type": "FeatureCollection", "features": feats}, open(out / "zuteilung.geojson", "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    L = lambda i: {"linie": lines[i]["ref"], "betreiber": lines[i]["betreiber"], "name": sorted(lines[i]["namen"])[:1], "teilregion": zu[i]}
    json.dump({"stand": dt.date.today().isoformat(), "regionen": regs, "schnitt_promille": round(prom, 1), "grenzwerte": g,
               "schnitte": [{"zwischen": list(k), "zellen": v} for k, v in ab.most_common()],
               "warnungen": warn, "neu": [] if erstes_mal else [L(i) for i in neu], "verschwunden": verschwunden},
              open(out / "zuteilung.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("Teilregionen: " + ", ".join(f"{r['id']} {r['linien']}+{r['selten']}" for r in regs), file=sys.stderr)
    print(f"neu zugeteilt: {len(neu)}, verschwunden: {len(verschwunden)}, geschnitten {prom:.1f} ‰", file=sys.stderr)
    if not erstes_mal:
        for i in neu[:40]:
            print(f"  neu: {lines[i]['ref']} {lines[i]['betreiber']} -> {zu[i]}", file=sys.stderr)
    for w in warn:
        print(f"::warning title=Neuer Schnitt lohnt sich::{w}")


if __name__ == "__main__":
    main()
