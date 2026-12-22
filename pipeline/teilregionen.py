"""Teilregionen vorschlagen: Bus-, Tram- und Schifflinien so in Gruppen teilen, dass zwischen den
Gruppen möglichst wenig gemeinsame Strecke liegt. Jede Linie gehört ganz zu einer Gruppe (nichts wird
abgeschnitten). Selten fahrende Linien (Fernbusse, Nachtlinien, touristische und saisonale Linien) zählen
beim Schneiden nicht: erkannt am Namen und, mit --gtfs, an weniger als 12 Kursen an den drei Bezugstagen.
Die Bahn wird nicht geteilt (eigene, landesweite Gruppe).

Vorgehen:
  1. Jede Linie als Menge von Rasterzellen (ca. 200 m) entlang ihres Verlaufs.
  2. Gewicht zwischen zwei Linien = Anzahl gemeinsamer Zellen (= gemeinsam befahrene Strecke).
  3. Gemeinschaften im Liniengraphen (Louvain): Liniennetze, die stark zusammenhängen (eine Stadt,
     ein Tal) landen zusammen.
     Stadt- und Ortsnetze (Betreiber, deren Linien alle in einem kleinen Gebiet liegen, z. B. Bernmobil)
     werden vorher fest verbunden, damit sie nie geteilt werden.
  4. Kleine Gemeinschaften mit dem Nachbarn verschmelzen, mit dem sie am meisten Strecke teilen,
     bis jede Gruppe zwischen --min und --max Linien hat.

Aufruf:
  python pipeline/teilregionen.py data/work/network.pkl --betreiber config/betreiber.json \\
      --out web/data/teilregionen [--max 450 --min 120]
"""
import argparse
import collections
import json
import pathlib
import re
import sys

import networkx as nx
from shapely.geometry import mapping
from shapely.ops import unary_union

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import tf2loom  # noqa: E402
import gtfs_check  # noqa: E402
from transitforge import TransitRouteNetwork  # noqa: E402

STRASSE = {"bus", "tram", "ferry"}
SELTEN_TEXT = re.compile(r"flix|eurobus|eurolines|blablacar|blablabus|nacht|night|moonliner|"
                         r"ski.?bus|skibus|extrafahrt|charter|hockey|messe|event", re.I)
SELTEN_REF = re.compile(r"^(M\s?\d{1,3}|N\s?\d{1,4}|E\d{1,3})$", re.I)
ZELLE = (0.002, 0.003)   # Grad Breite/Länge, ca. 220 m


def zellen(geom, schritt=0.0008):
    out = set()
    for g in getattr(geom, "geoms", [geom]):
        n = max(2, int(g.length / schritt))
        for i in range(n + 1):
            p = g.interpolate(i / n, normalized=True)
            out.add((int(p.y // ZELLE[0]), int(p.x // ZELLE[1])))
    return out


def linien_sammeln(net, aliases):
    """Alle Bus-, Tram- und Schifflinien: ID -> {ref, mode, betreiber, namen, relationen, geoms, selten, zellen}."""
    cl = tf2loom.line_clusters(net, STRASSE, aliases)

    # Linien sammeln (wie tf2loom: Verkehrsmittel + Betreiber + Nummer, weit Entferntes getrennt)
    lines = {}
    for rid, r in net.routes.items():
        mode = tf2loom.MODES.get(r.route_type)
        if mode not in STRASSE or r.geometry is None:
            continue
        who = tf2loom.canonical(r.operator or r.network or "ohne Betreiber", aliases)
        ref = (r.ref or r.name or str(rid)).strip()
        lid = tf2loom.slug(f"{mode}_{who}_{ref}") + cl.get(rid, "")
        L = lines.setdefault(lid, {"id": lid, "ref": ref, "mode": mode, "betreiber": who, "namen": set(),
                                   "relationen": [], "geoms": [], "selten": False})
        L["relationen"].append(rid)
        L["geoms"].append(r.geometry)
        if r.name:
            L["namen"].add(r.name)
        if SELTEN_REF.match(ref) or SELTEN_TEXT.search(f"{who} {r.network or ''} {r.name or ''}"):
            L["selten"] = True
    print(f"{len(lines)} Linien (Bus/Tram/Schiff), davon selten: {sum(L['selten'] for L in lines.values())}", file=sys.stderr)

    for lid, L in lines.items():
        L["zellen"] = set().union(*(zellen(g) for g in L["geoms"]))
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("network")
    ap.add_argument("--betreiber", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max", type=int, default=450, help="höchstens so viele Linien je Teilregion")
    ap.add_argument("--min", type=int, default=120, help="kleinere Gruppen werden verschmolzen")
    ap.add_argument("--aufloesung", type=float, default=1.0, help="Louvain-Auflösung (grösser = kleinere Gemeinschaften)")
    ap.add_argument("--gtfs", help="Fahrplan (GTFS-ZIP): Linien mit weniger als --selten Kursen gelten als selten")
    ap.add_argument("--selten", type=int, default=12, help="Kurse an Mi+Sa+So zusammen, darunter = selten")
    ap.add_argument("--ortsnetz-km", type=float, default=30, help="Betreiber, deren Linien alle in so einem Gebiet liegen, nie teilen")
    a = ap.parse_args()

    net = TransitRouteNetwork.load(a.network)
    aliases = tf2loom.load_aliases(a.betreiber)
    lines = linien_sammeln(net, aliases)

    if a.gtfs:
        # Kurse je OSM-Linie: Fahrplan-Haltefolgen mit passender Nummer, deren Halte im Gebiet der Linie liegen
        ref_dates = gtfs_check.bezugstage(a.gtfs)
        ch = {"ch": [45.8, 5.95, 47.81, 10.5]}
        st_station, patterns, _ = gtfs_check.read_gtfs(a.gtfs, ch, aliases, ref_dates)
        cell_of = {k: (int(g["lat"] // ZELLE[0]), int(g["lon"] // ZELLE[1])) for k, g in st_station.items()}
        by_ref = collections.defaultdict(list)
        for (short, mode, agency), cnt in patterns.items():
            by_ref[(gtfs_check.nref(short), mode)].append(cnt)
        n_sel = 0
        for lid, L in lines.items():
            near = set()
            for (y, x) in L["zellen"]:
                near.update((y + dy, x + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1))
            kurse, gefunden = 0, False
            for v in gtfs_check.ref_variants(L["ref"], next(iter(L["namen"]), "")):
                for cnt in by_ref.get((v, L["mode"]), []):
                    for pat, c in cnt.items():
                        if sum(1 for k in pat if cell_of.get(k) in near) >= 2:
                            kurse += c
                            gefunden = True
            L["kurse"] = kurse if gefunden else None
            if gefunden and kurse < a.selten and not L["selten"]:
                L["selten"] = True
                n_sel += 1
        print(f"Fahrplan: {sum(1 for L in lines.values() if L.get('kurse') is not None)} Linien gefunden, "
              f"{n_sel} zusätzlich als selten erkannt (< {a.selten} Kurse an {', '.join(map(str, ref_dates))})", file=sys.stderr)

    # Rasterzellen und Nachbarschaft
    idx = collections.defaultdict(set)
    for lid, L in lines.items():
        if not L["selten"]:
            for c in L["zellen"]:
                idx[c].add(lid)
    G = nx.Graph()
    for lid, L in lines.items():
        if not L["selten"]:
            G.add_node(lid)
    w = collections.Counter()
    for c, ls in idx.items():
        ls = sorted(ls)
        for i in range(len(ls)):
            for j in range(i + 1, len(ls)):
                w[(ls[i], ls[j])] += 1
    for (x, y), k in w.items():
        G.add_edge(x, y, weight=k)
    # Orts- und Stadtnetze: alle Linien eines Betreibers, die zusammen in ein kleines Gebiet passen
    by_op = collections.defaultdict(list)
    for lid, L in lines.items():
        if not L["selten"]:
            by_op[L["betreiber"]].append(lid)
    km = a.ortsnetz_km / 111.0
    ortsnetze = []
    for op, ids in by_op.items():
        if len(ids) < 3:
            continue
        ys = [y * ZELLE[0] for i in ids for (y, x) in lines[i]["zellen"]]
        xs = [x * ZELLE[1] for i in ids for (y, x) in lines[i]["zellen"]]
        if max(ys) - min(ys) <= km and (max(xs) - min(xs)) * 0.68 <= km:
            ortsnetze.append((op, len(ids)))
            for i in ids[1:]:
                G.add_edge(ids[0], i, weight=G.get_edge_data(ids[0], i, {}).get("weight", 0) + 10000)
    print(f"Ortsnetze nie geteilt: {len(ortsnetze)} Betreiber, z. B. "
          + ", ".join(f"{o} ({n})" for o, n in sorted(ortsnetze, key=lambda x: -x[1])[:12]), file=sys.stderr)
    print(f"Liniengraph: {G.number_of_nodes()} Linien, {G.number_of_edges()} Nachbarschaften", file=sys.stderr)

    comms = [set(c) for c in nx.community.louvain_communities(G, weight="weight", resolution=a.aufloesung, seed=1)]
    print(f"Louvain: {len(comms)} Gemeinschaften", file=sys.stderr)

    def centre(ids):
        ys = [y for i in ids for (y, x) in lines[i]["zellen"]]
        xs = [x for i in ids for (y, x) in lines[i]["zellen"]]
        return (sum(ys) / len(ys) * ZELLE[0], sum(xs) / len(xs) * ZELLE[1])

    # Verschmelzen: kleinste Gruppe zum Nachbarn mit der meisten gemeinsamen Strecke
    # (ohne gemeinsame Strecke: zum nächstgelegenen), solange die Obergrenze nicht überschritten wird
    owner = {i: k for k, c in enumerate(comms) for i in c}
    groups = {k: set(c) for k, c in enumerate(comms)}
    while True:
        small = sorted((k for k, g in groups.items() if len(g) < a.min), key=lambda k: len(groups[k]))
        merged = False
        for k in small:
            inter = collections.Counter()
            for i in groups[k]:
                for j, d in G[i].items():
                    if owner[j] != k:
                        inter[owner[j]] += d["weight"]
            cand = [(wt, o) for o, wt in inter.items() if len(groups[o]) + len(groups[k]) <= a.max]
            if not cand:
                cy, cx = centre(groups[k])
                cand = []
                for o, g in groups.items():
                    if o != k and len(g) + len(groups[k]) <= a.max:
                        oy, ox = centre(g)
                        cand.append((-((oy - cy) ** 2 + (ox - cx) ** 2), o))
            if not cand:
                continue
            _, o = max(cand)
            for i in groups[k]:
                owner[i] = o
            groups[o] |= groups.pop(k)
            merged = True
            break
        if not merged:
            break
    # stabile Nummerierung von West nach Ost
    order = sorted(groups, key=lambda k: centre(groups[k])[1])
    names = {k: f"t{n + 1}" for n, k in enumerate(order)}

    # seltene Linien: zur Gruppe, mit der sie am meisten Zellen teilen (nur für die Zuteilung)
    cell_owner = {}
    for k, g in groups.items():
        for i in g:
            for c in lines[i]["zellen"]:
                cell_owner.setdefault(c, collections.Counter())[k] += 1
    selten_zu = {}
    for lid, L in lines.items():
        if L["selten"]:
            cnt = collections.Counter()
            for c in L["zellen"]:
                if c in cell_owner:
                    cnt[cell_owner[c].most_common(1)[0][0]] += 1
            selten_zu[lid] = cnt.most_common(1)[0][0] if cnt else order[0]

    # Schnitt: gemeinsame Strecke zwischen Gruppen und die Linien daran
    cut = collections.Counter()
    cut_lines = collections.defaultdict(collections.Counter)
    for (x, y), k in w.items():
        if owner[x] != owner[y]:
            pair = tuple(sorted((names[owner[x]], names[owner[y]])))
            cut[pair] += k
            cut_lines[pair][lines[x]["ref"] + " " + lines[x]["betreiber"]] += k
            cut_lines[pair][lines[y]["ref"] + " " + lines[y]["betreiber"]] += k
    total = sum(w.values())

    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    feats, regs = [], []
    for k in order:
        ids = groups[k]
        sel = [i for i, g in selten_zu.items() if g == k]
        hull = unary_union([g.buffer(0.01) for i in ids for g in lines[i]["geoms"]]).simplify(0.005)
        bounds = hull.bounds
        regs.append({"id": names[k], "linien": len(ids), "selten": len(sel), "relationen": sum(len(lines[i]["relationen"]) for i in ids),
                     "bbox": [round(bounds[1], 3), round(bounds[0], 3), round(bounds[3], 3), round(bounds[2], 3)],
                     "linien_ids": sorted(ids), "selten_ids": sorted(sel),
                     "relationen_ids": sorted(r for i in list(ids) + sel for r in lines[i]["relationen"])})
        feats.append({"type": "Feature", "geometry": mapping(hull),
                      "properties": {"id": names[k], "linien": len(ids), "selten": len(sel),
                                     "beispiele": sorted({lines[i]["ref"] + " " + lines[i]["betreiber"] for i in ids})[:12]}})
    schnitt = [{"zwischen": list(pq), "gemeinsame_zellen": k, "anteil_promille": round(1000 * k / total, 1),
                "linien": [n for n, _ in cut_lines[pq].most_common(10)]} for pq, k in cut.most_common()]
    # Punkte, an denen geschnitten wird (Zellen mit Linien aus verschiedenen Gruppen)
    for c, ls in idx.items():
        gs = {names[owner[i]] for i in ls}
        if len(gs) > 1:
            y, x = (c[0] + .5) * ZELLE[0], (c[1] + .5) * ZELLE[1]
            feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(x, 5), round(y, 5)]},
                          "properties": {"schnitt": sorted(gs), "linien": sorted(lines[i]["ref"] + " " + lines[i]["betreiber"] for i in ls)}})
    json.dump({"type": "FeatureCollection", "features": feats}, open(out / "vorschlag.geojson", "w"), ensure_ascii=False)
    json.dump({"parameter": {"max": a.max, "min": a.min, "aufloesung": a.aufloesung},
               "gemeinsame_strecke_gesamt": total, "geschnitten": sum(cut.values()),
               "teilregionen": regs, "schnitte": schnitt}, open(out / "vorschlag.json", "w"), ensure_ascii=False, indent=1)
    print(f"{len(regs)} Teilregionen: " + ", ".join(f"{r['id']} {r['linien']}+{r['selten']}" for r in regs), file=sys.stderr)
    print(f"geschnittene gemeinsame Strecke: {sum(cut.values())} von {total} Zellen ({1000 * sum(cut.values()) / total:.1f} ‰)", file=sys.stderr)
    for s in schnitt[:15]:
        print(f"  {s['zwischen']}: {s['gemeinsame_zellen']} Zellen, Linien {', '.join(s['linien'][:6])}", file=sys.stderr)


if __name__ == "__main__":
    main()
