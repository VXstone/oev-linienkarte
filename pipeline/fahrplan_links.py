"""Fahrplanfeld je Linie und amtlicher Name je Haltestelle, für die Links in der Karte.

Aufruf: python pipeline/fahrplan_links.py [--felder ttfn.csv] [--gtfs data/raw/gtfs.zip] [--teile web/data/teile]

Fahrplanfelder: Datensatz «Fahrplanfeldnummern» (atlas, opendata.swiss). Darin stehen Nummer (30.044 = Region 30,
Linie 044), Geschäftsorganisation und Beschreibung («Thun - Thierachern - Blumenstein»), aber kein Bezug zu OSM.
Zuordnung über Liniennummer + Orte der Beschreibung, die unter den Haltestellen der Linie vorkommen; aus den sicheren
Treffern lernen wir, welcher Betreiber zu welcher Organisation gehört und wo eine Fahrplanregion liegt, und ordnen
damit den Rest zu. Unsichere Fälle bekommen keinen Link. Bahnlinien laufen oft über mehrere Felder: alle, von deren
Orten mindestens zwei an der Linie liegen.

Ausgabe: <teile>/fahrplanfelder.json {linie: [[nummer, beschreibung], …]}, <teile>/<teil>/halte.json {name: [[lat, lon, amtlicher Name], …]}
"""
import argparse
import collections
import csv
import io
import json
import math
import pathlib
import re
import unicodedata
import urllib.request
import zipfile

UA = {"User-Agent": "oev-linienkarte (github.com/VXstone/oev-linienkarte)"}
CKAN = "https://ckan.opendata.swiss/api/3/action/package_show?id=fahrplanfeldnummern-v2"
DIREKT = ("https://data.opentransportdata.swiss/dataset/15775155-6ccb-4dd6-9cc4-01b8b98f6bd1/resource/"
          "1bd73a68-eb0e-4ef0-85b3-1d19e2accc7e/download/actual-date-timetable-field-number.csv")
KOPIE = pathlib.Path("config/fahrplanfelder.csv")
SPALTEN = ["number", "businessOrganisation", "meanOfTransport", "status", "descriptionOutwardLine1", "descriptionOutwardLine2", "descriptionOutwardLine3"]
ART = {"BUS": "bus", "TRAM": "tram", "BOAT": "ferry", "TRAIN": "train", "RACK_RAILWAY": "train", "METRO": "metro",
       "CABLE_RAILWAY": "funi", "CABLE_CAR": "seil", "CHAIRLIFT": "seil", "ELEVATOR": "seil"}
FUELL = {"bahnhof", "bhf", "bf", "gare", "stazione", "station", "dorf", "post", "linie", "ligne", "linea", "linien", "lignes", "nachtbus",
         "ortsbus", "stadtbus", "rundkurs", "via", "und", "der", "les", "des", "zug", "schulbus", "sbb", "cff", "ffs", "platz", "place",
         "village", "zentrum", "centre", "nord", "sud", "ost", "west", "kirche", "schulhaus", "spital", "hopital"}


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower().replace("ß", "ss"))
    return "".join(c for c in s if not unicodedata.combining(c))


def worte(s):
    return {w for w in re.findall(r"[a-z]{3,}", norm(s)) if w not in FUELL}


def orte(beschreibung):
    """Orte in Reihenfolge, je Ort die Schreibweisen: «Bern - Biel/Bienne (- Lyss)» -> [[{bern}], [{biel}, {bienne}], [{lyss}]]"""
    b = re.sub(r"\((?:linie|ligne|linea|rer)[^)]*\)", " ", beschreibung, flags=re.I)
    teile = ([w for w in map(worte, t.split("/")) if w] for t in re.split(r"\s[-–/]\s*|[();]|\s*[-–]\s", b))
    return [t for t in teile if t]


def nummern(feld):
    """Liniennummern, die zu einem Feld gehören: letzte drei Stellen und ausdrücklich genannte («Linie 541»)."""
    n = set()
    m = re.fullmatch(r"\d\d\.(\d{3})(?:\.\d+)?", feld["number"])
    if m:
        n.add(m.group(1).lstrip("0") or "0")
    for t in re.findall(r"(?:lini[ea]n?|lignes?|linee?)\s*((?:[A-Z]{0,3}\s?\d+[a-z]?(?:\s*(?:,|/|\+|und|et|e)\s*)?)+)", feld["text"], flags=re.I):
        n |= {x.replace(" ", "").upper().lstrip("0") for x in re.findall(r"[A-Z]{0,3}\s?\d+[a-z]?", t, flags=re.I)}
    return n


def felder_holen():
    """Datensatz laden; ist er gerade nicht erreichbar, die letzte gute Kopie aus dem Repo nehmen."""
    hol = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()

    def ueber_katalog():
        res = json.loads(hol(CKAN))["result"]["resources"]
        return hol(next(r["url"] for r in res if "actual-date" in r["url"]))

    for name, weg in (("Katalog", ueber_katalog), ("Direktadresse", lambda: hol(DIREKT))):
        try:
            roh = weg()
            zeilen = list(csv.DictReader(io.StringIO(roh.decode("utf-8-sig")), delimiter=";"))
            if len(zeilen) < 1500 or not set(SPALTEN) <= set(zeilen[0]):
                raise ValueError(f"unerwarteter Inhalt ({len(zeilen)} Zeilen)")
            with open(KOPIE, "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, SPALTEN, delimiter=";", extrasaction="ignore", lineterminator="\n")
                w.writeheader()
                w.writerows(sorted(zeilen, key=lambda r: r["number"]))
            return roh
        except Exception as e:
            print(f"::warning::Fahrplanfeldnummern über {name} nicht geladen: {e}")
    print("Letzte gute Kopie wird verwendet")
    return KOPIE.read_bytes()


def felder_lesen(pfad):
    roh = pathlib.Path(pfad).read_bytes() if pfad else felder_holen()
    out = []
    for r in csv.DictReader(io.StringIO(roh.decode("utf-8-sig")), delimiter=";"):
        art = ART.get(r["meanOfTransport"])
        if not art or r["status"] != "VALIDATED":
            continue
        text = " ".join(r[f"descriptionOutwardLine{i}"].strip() for i in (1, 2, 3)).strip()
        f = {"number": r["number"], "org": r["businessOrganisation"], "text": re.sub(r"\s+", " ", text), "art": art, "haupt": worte(r["descriptionOutwardLine1"])}
        f["orte"], f["nr"], f["region"] = orte(f["text"]), nummern(f), r["number"].split(".")[0] if "." in r["number"] else None
        out.append(f)
    # «250.1» mit gleicher Strecke wie «250» ist ein Doppel; das PDF dazu ist teils veraltet
    haupt = {f["number"]: f["haupt"] for f in out}
    return [f for f in out if not ("." in f["number"] and haupt.get(f["number"].rsplit(".", 1)[0]) == f["haupt"])]


def linien_lesen(teile):
    """Je Linie: Nummer, Betreiber, Art, Wörter der Haltestellen, Mitte."""
    out = {}
    for lj in sorted(teile.glob("*/lines.json")):
        lines = json.load(open(lj, encoding="utf-8"))
        name, ns, halte = {}, {}, collections.defaultdict(dict)
        feats = json.load(open(lj.with_name("loom.json"), encoding="utf-8"))["features"]
        for f in feats:
            if f["geometry"]["type"] == "Point" and f["properties"].get("station_label"):
                p = f["properties"]
                name[p["id"]], ns[p["id"]] = (p["station_label"], f["geometry"]["coordinates"]), set(p.get("not_serving") or [])
        for f in feats:
            if f["geometry"]["type"] == "LineString":
                for k in ("from", "to"):
                    n = f["properties"][k]
                    if n in name:
                        for q in f["properties"]["lines"]:
                            if q["id"] not in ns[n]:
                                halte[q["id"]][n] = name[n]
        for i, L in lines.items():
            h = list(halte[i].values())
            w = set().union(*(worte(x[0]) for x in h)) if h else set()
            out[i] = {"id": i, "nr": re.sub(r"\s", "", str(L["label"])).upper().lstrip("0"), "wer": L["betreiber"],
                      "art": "metro" if L["mode"] == "metro" else L["mode"], "halt": w, "titel": set().union(*(worte(n) for n in L.get("namen") or [""])),
                      "namen": [worte(x[0]) for x in h], "mitte": L.get("mitte") or (h and [h[0][1][1], h[0][1][0]])}
    return out


def km(a, b):
    return math.hypot((a[0] - b[0]) * 111, (a[1] - b[1]) * 76)


def treffer(l, f):
    """Wie viele Orte der Beschreibung liegen an der Linie? (Anzahl, Anteil)"""
    if not f["orte"]:
        return 0, 0.0
    alle = l["halt"] | l["titel"]
    n = sum(1 for o in f["orte"] if any(x & alle for x in o))
    return n, n / len(f["orte"])


def zuordnen(linien, felder):
    je_nr = collections.defaultdict(list)
    for f in felder:
        if f["art"] in ("bus", "tram", "ferry", "metro"):
            for n in f["nr"]:
                je_nr[n].append(f)
    erg, stimmen, orte_region = {}, collections.defaultdict(collections.Counter), collections.defaultdict(list)
    strasse = [l for l in linien.values() if l["art"] not in ("train",)]
    passt = lambda l, f: f["art"] == l["art"] or {f["art"], l["art"]} <= {"tram", "metro"}
    # 1. Durchgang: Nummer und mindestens zwei Orte (oder alle)
    for l in strasse:
        k = sorted(((*treffer(l, f), f) for f in je_nr.get(l["nr"], []) if passt(l, f)), key=lambda x: (-x[0], -x[1]))
        if k and k[0][0] >= 2 and k[0][1] >= .5 and (len(k) == 1 or k[0][:2] > k[1][:2]):
            erg[l["id"]] = [k[0][2]]
            stimmen[l["wer"]][k[0][2]["org"]] += 1
            if k[0][2]["region"] and l["mitte"]:
                orte_region[k[0][2]["region"]].append(l["mitte"])
    # 2. Durchgang: Nummer, bekannte Organisation des Betreibers, in der Nähe der Fahrplanregion
    for l in strasse:
        if l["id"] in erg or not l["mitte"]:
            continue
        k = []
        for f in je_nr.get(l["nr"], []):
            if not passt(l, f):
                continue
            n, anteil = treffer(l, f)
            org = stimmen[l["wer"]][f["org"]] > 0
            nah = sorted(km(l["mitte"], m) for m in orte_region.get(f["region"], []))
            in_region = bool(nah) and nah[min(2, len(nah) - 1)] < 12
            punkte = 2 * n + 2 * org + in_region
            if in_region and (org and n >= 1 or org and not f["orte"] or n >= 2 or org and len(l["halt"]) and n == 0 and nah[0] < 5):
                k.append((punkte, anteil, f))
        k.sort(key=lambda x: (-x[0], -x[1]))
        if k and (len(k) == 1 or k[0][:2] > k[1][:2]):
            erg[l["id"]] = [k[0][2]]
    # Seilbahnen: Die Liniennummer im Fahrplan ist meist gleich die Nummer des Fahrplanfelds, sonst müssen alle Orte passen
    for l in linien.values():
        if l["art"] in ("funi", "seil"):
            k = [f for f in felder if f["art"] in ("funi", "seil") and f["number"] == l["nr"]] or \
                [f for f in felder if f["art"] in ("funi", "seil") and len(f["orte"]) >= 2 and treffer(l, f)[1] == 1]
            if len(k) == 1:
                erg[l["id"]] = k
    # Bahn und Schiff: alle Felder, von deren Orten mindestens zwei aufeinanderfolgende an der Linie liegen.
    # Nennt ein Feld andere S-Bahn-Nummern, gehört eine S-Bahn nicht hinein; reine S-Bahn-Felder (Zürich, 800.xx) auch kein IR/IC.
    for l in linien.values():
        if l["art"] not in ("train", "ferry") or l["id"] in erg:
            continue
        k = []
        for f in felder:
            if f["art"] != l["art"]:
                continue
            genannt = {x.replace(" ", "").upper() for x in re.findall(r"\b(?:SN|S|RE|R|IR|IC)\s?\d+\b", f["text"])}
            selbst = l["nr"] in genannt
            if genannt and not selbst and (l["nr"].startswith("S") or f["number"].startswith("800.")):
                continue
            da = [any(x <= n for n in l["namen"] for x in o) for o in f["orte"]]
            n = sum(da)
            if n >= 2 and any(a and b for a, b in zip(da, da[1:])):
                k.append((selbst, n / len(da), n, f))
        k.sort(key=lambda x: (-x[0], -x[2], -x[1]))
        if k:
            gut = [x for x in k if x[0] or x[1] >= .5] or k[:2]
            erg[l["id"]] = [x[3] for x in gut[:6]]
    return erg


def halte_schreiben(teile, gtfs):
    """Amtlicher Name («Blumenstein, Dorf») zu jeder gezeichneten Haltestelle, aus stops.txt."""
    z = zipfile.ZipFile(gtfs)
    gitter, g = collections.defaultdict(dict), .005
    for r in csv.DictReader(io.TextIOWrapper(z.open("stops.txt"), "utf-8-sig")):
        la, lo = float(r["stop_lat"]), float(r["stop_lon"])
        gitter[int(la / g), int(lo / g)].setdefault((r["stop_name"], round(la, 3), round(lo, 3)), (la, lo))
    kurz = lambda s: re.sub(r"[^a-z0-9]", "", norm(s))
    ges = ok = 0
    for gj in sorted(teile.glob("*/loom.json")):
        out = collections.defaultdict(list)
        for f in json.load(open(gj, encoding="utf-8"))["features"]:
            name = f["properties"].get("station_label") if f["geometry"]["type"] == "Point" else None
            if not name:
                continue
            ges += 1
            lo, la = f["geometry"]["coordinates"][:2]
            a, wa, best = kurz(name), worte(name) | set(re.findall(r"[a-z0-9]+", norm(name))), None
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    for (n, _, _), (x, y) in gitter.get((int(la / g) + i, int(lo / g) + j), {}).items():
                        d = km((la, lo), (x, y)) * 1000
                        if d > 450:
                            continue
                        b, hinten = kurz(n), kurz(n.split(",")[-1])
                        wb = set(re.findall(r"[a-z0-9]+", norm(n)))
                        gleich = 3 if a == b else 2 if a == hinten or a.endswith(hinten) and len(hinten) > 3 else 1 if len(wa & wb) / len(wa | wb) >= .5 else 0
                        if not gleich and d < 25:
                            gleich = .5
                        if gleich and (best is None or (gleich, -d) > best[:2]):
                            best = (gleich, -d, n)
            if best:
                ok += 1
                e = [round(la, 4), round(lo, 4), best[2]]
                if not any(x[2] == e[2] and km(x, e) < .3 for x in out[name]):
                    out[name].append(e)
        gj.with_name("halte.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(f"Haltestellen: {ok} von {ges} mit amtlichem Namen")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--felder")
    ap.add_argument("--gtfs")
    ap.add_argument("--teile", default="web/data/teile")
    a = ap.parse_args()
    teile = pathlib.Path(a.teile)
    felder, linien = felder_lesen(a.felder), linien_lesen(teile)
    erg = zuordnen(linien, felder)
    out = {i: [[f["number"], f["text"]] for f in fs] for i, fs in sorted(erg.items())}
    (teile / "fahrplanfelder.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    z = collections.Counter(l["art"] for l in linien.values())
    print(f"Fahrplanfelder: {len(felder)} gelesen; zugeordnet " + ", ".join(f"{k} {sum(1 for i in erg if linien[i]['art'] == k)}/{n}" for k, n in z.most_common()))
    if a.gtfs:
        halte_schreiben(teile, a.gtfs)


if __name__ == "__main__":
    main()
