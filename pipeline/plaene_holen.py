"""Offizielle Liniennetzpläne laden, Linienfarben auslesen und den OSM-Linien zuordnen.

Ergebnis: config/farben_auto.json (Regeln wie in farben.json, gelten nach den Regeln von Hand) und
web/data/teile/plaene_auto.json (Bericht). Die PDFs bleiben im Arbeitsordner und werden nicht eingecheckt.

Zuordnung vorsichtig: Eine Linie bekommt die Farbe nur, wenn ihre Nummer im Plan steht UND ein Ort aus ihrem
OSM-Namen im Plan vorkommt UND sie dort liegt, wo die meisten Linien des Plans liegen.
Sicher (>= 3 Fundstellen, >= 80 % einig): geht vor OSM. Sonst nur, wenn OSM keine Farbe hat.
"""
import argparse
import hashlib
import collections
import html
import json
import pathlib
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import urllib.robotparser

import pymupdf

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from farben_aus_plan import analyse  # noqa: E402

UA = "oev-linienkarte (github.com/VXstone/oev-linienkarte)"
ROOT = pathlib.Path(__file__).resolve().parents[1]
ROBOTS, PAUSE, LETZTER, AUSFALL = {}, {}, {}, collections.Counter()


def erlaubt(url):
    p = urllib.parse.urlsplit(url)
    if p.netloc not in ROBOTS:
        rp = urllib.robotparser.RobotFileParser()
        try:
            rp.parse(urllib.request.urlopen(urllib.request.Request(f"{p.scheme}://{p.netloc}/robots.txt", headers={"User-Agent": UA}), timeout=30)
                     .read().decode("utf-8", "replace").splitlines())
        except Exception:
            rp.allow_all = True
        ROBOTS[p.netloc] = rp
    return ROBOTS[p.netloc].can_fetch(UA, url)


def sauber(url):
    p = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((p.scheme, p.netloc, urllib.parse.quote(urllib.parse.unquote(p.path)), p.query, ""))


def hole(url):
    url = sauber(url)
    if not erlaubt(url):
        raise RuntimeError("laut robots.txt nicht erlaubt")
    host = urllib.parse.urlsplit(url).netloc
    if AUSFALL[host] >= 2:
        raise RuntimeError("Server antwortet nicht mehr, für diesen Lauf übersprungen")
    warten = max(PAUSE.get(host, 2), float(ROBOTS[host].crawl_delay(UA) or 0) if ROBOTS[host].default_entry or ROBOTS[host].entries else 0)
    time.sleep(max(0.0, LETZTER.get(host, 0) + warten - time.time()))
    try:
        b = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=45).read()
        AUSFALL[host] = 0
        return b
    except Exception as e:
        if "refused" in str(e):   # Server will gerade nicht mehr: in Ruhe lassen
            AUSFALL[host] = 99
        elif "timed out" in str(e):
            AUSFALL[host] += 1
            LETZTER[host] = time.time() + 45   # nach einem Ausfall länger Pause
            raise
        raise
    finally:
        LETZTER[host] = max(LETZTER.get(host, 0), time.time())


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower().replace("ß", "ss"))
    return re.sub(r"[^a-z]", "", "".join(c for c in s if not unicodedata.combining(c)))


def orte(L):
    """Ortsnamen aus «Bus 631: Köniz, Zentrum → Riggisberg, Post»"""
    out = set()
    for n in L.get("namen", []):
        n = re.sub(r"^[^:]{1,25}:\s*", "", n)
        for t in re.split(r"=>|→|<=>|↔|⇒|->| - | – |>", n):
            t = re.sub(r"\(.*?\)", "", t)
            for x in (t.split(",")[0], re.split(r"[ ,/]", t.strip())[0]):
                x = norm(x)
                if len(x) >= 4 and x not in ("bahnhof", "gare", "post", "dorf"):
                    out.add(x)
    return out


def quellen(cfg):
    out, gesehen = [], set()
    aus = re.compile(cfg["aus"], re.I)

    def dazu(von, name, url):
        k = sauber(url).split("?")[0].lower()
        if k not in gesehen:
            gesehen.add(k)
            out.append({"von": von, "name": name, "url": url})
    for p in cfg["plaene"]:
        dazu(p["von"], p["name"], p["url"])
    for s in cfg["seiten"]:
        try:
            t = hole(s["url"]).decode("utf-8", "replace")
        except Exception as e:
            print(f"-- Seite {s['url']}: {e}")
            continue
        n = 0
        for m in re.finditer(r'href="([^"]+\.pdf[^"]*)"', t, re.I):
            u = urllib.parse.urljoin(s["url"], html.unescape(m.group(1)))
            f = urllib.parse.unquote(u.split("/")[-1].split("?")[0])
            if re.search(s["muster"], f, re.I) and not aus.search(f):
                dazu(s["von"], re.sub(r"[-_ ]+", " ", f.rsplit(".", 1)[0]), u)
                n += 1
        print(f"Seite {s['url']}: {n} Pläne")
    for i in cfg["zvv_nummern"]:
        dazu("ZVV", f"Regionalnetz {i:02d}", cfg["zvv_regionalnetz"].format(i))
    return out


def stand(text):
    m = re.search(r"(?:g[üu]ltig\s*ab|valable\s*d[èe]s\s*le|stand|ab|dal)\s*:?\s*(\d{1,2}\.\s?(?:\d{1,2}\.|\w+)\s?20\d\d|\d{1,2}\s\w+\s20\d\d)", text, re.I)
    return re.sub(r"\s+", " ", m.group(1)) if m else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--work", default="data/plaene")
    ap.add_argument("--data", default=str(ROOT / "web/data"))
    ap.add_argument("--nur", help="nur diese lokale PDF-Datei auswerten (Test)")
    ap.add_argument("--minuten", type=float, default=45, help="danach nichts mehr laden, Ergebnis schreiben")
    a = ap.parse_args()
    work = pathlib.Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    data = pathlib.Path(a.data)
    lines = {}
    for f in (data / "teile").glob("*/lines.json"):
        lines.update(json.load(open(f, encoding="utf-8")))
    bb = {x["id"]: x["bb"] for x in json.load(open(data / "teile/suche.json", encoding="utf-8"))}
    nach_nr = collections.defaultdict(list)
    for i, L in lines.items():
        if L["mode"] in ("bus", "tram") and i in bb:
            m = L.get("mitte") or [(bb[i][0] + bb[i][2]) / 2, (bb[i][1] + bb[i][3]) / 2]
            nach_nr[L["label"].strip()].append((i, m, orte(L)))
    cfg = json.load(open(ROOT / "config/plaene.json", encoding="utf-8"))
    PAUSE.update(cfg.get("pause_s", {}))
    ende = time.time() + a.minuten * 60
    q = [{"von": "Test", "name": a.nur, "url": None}] if a.nur else quellen(cfg)
    regeln, bericht, neu = [], [], collections.Counter()
    for k, p in enumerate(q):
        z = {"von": p["von"], "name": p["name"], "url": p["url"]}
        try:
            f = pathlib.Path(a.nur) if a.nur else work / (hashlib.sha1(sauber(p["url"]).encode()).hexdigest()[:16] + ".pdf")
            if not a.nur and not f.exists():   # schon geladene Pläne aus dem Cache
                if time.time() > ende:
                    raise RuntimeError("Zeit um, im nächsten Lauf")
                host = urllib.parse.urlsplit(p["url"]).netloc
                if neu[host] >= cfg.get("neu_pro_lauf", 20):
                    raise RuntimeError("folgt in einem der nächsten Läufe")
                neu[host] += 1
                b = hole(p["url"])
                if not b.startswith(b"%PDF"):
                    raise RuntimeError("keine PDF-Datei")
                f.write_bytes(b)
            text = "\n".join(s.get_text() for s in pymupdf.open(f))
            farben = analyse(str(f), mehr=True)
        except Exception as e:
            if "404" not in str(e):
                print(f"-- {p['name']}: {e}")
                bericht.append({**z, "fehler": str(e)[:120]})
            continue
        flach = norm(text)
        z["stand"] = stand(text)
        kand = [(n, i, m, sum(x in flach for x in o) / len(o)) for n in farben for i, m, o in nach_nr.get(n, []) if any(x in flach for x in o)]
        # Schwerpunkt: Fenster (ca. 45 x 45 km) mit den meisten verschiedenen Nummern
        best = []
        for _, _, c, _ in kand:
            w = [x for x in kand if abs(x[2][0] - c[0]) < .22 and abs(x[2][1] - c[1]) < .32]
            if len({x[0] for x in w}) > len({x[0] for x in best}):
                best = w
        # gleiche Nummer mehrfach (Tram 10 Zürich, Bus 10 Baden): am meisten Orte im Plan, dann am nächsten zur Mitte
        if best:
            my, mx = sorted(x[2][0] for x in best)[len(best) // 2], sorted(x[2][1] for x in best)[len(best) // 2]
            je = collections.defaultdict(list)
            for x in best:
                je[x[0]].append(x)
            best = [min(v, key=lambda x: (-round(x[3], 1), abs(x[2][0] - my) + abs(x[2][1] - mx))) for v in je.values()]
        nummern = {x[0] for x in best}
        z.update(nummern_im_plan=len(farben), zugeordnet=len(nummern))
        bericht.append(z)
        print(f"   {p['von']} {p['name'][:60]}: {len(farben)} Nummern, {len(nummern)} zugeordnet, Stand {z['stand']}")
        if len(nummern) < 2:
            continue
        ys, xs = [x[2][0] for x in best], [x[2][1] for x in best]
        box = [round(min(ys) - .01, 3), round(min(xs) - .01, 3), round(max(ys) + .01, 3), round(max(xs) + .01, 3)]
        sicher = {n: farben[n]["farbe"] for n in nummern if farben[n]["art"] == "Kasten" and farben[n]["stimmen"] >= 3 and farben[n]["stimmen"] >= .8 * farben[n]["von"]}
        rest = {n: farben[n]["farbe"] for n in nummern - set(sicher) if farben[n]["stimmen"] >= 2 or farben[n]["art"] == "Kasten"}
        for teil, fb in ((False, sicher), (True, rest)):
            if fb:
                regeln.append({"name": f"{p['von']} – {p['name']}" + (f" ({z['stand']})" if z["stand"] else ""), "url": p["url"], "route": ["bus", "trolleybus", "tram"],
                               "betreiber": ".", "bbox": box, **({"nur_ohne_osm": True} if teil else {}), "farben": dict(sorted(fb.items())),
                               "linien": sorted({x[1] for x in best if x[0] in fb})})
    # Pläne mit kleinerem Gebiet zuerst: der Ausschnittsplan ist genauer als der Übersichtsplan
    regeln.sort(key=lambda r: (r["bbox"][2] - r["bbox"][0]) * (r["bbox"][3] - r["bbox"][1]))
    if a.nur:
        print(json.dumps(regeln, ensure_ascii=False)[:3000])
        return
    json.dump({"_info": "Automatisch erzeugt von pipeline/plaene_holen.py – nicht von Hand ändern. Regeln in farben.json gehen vor.", "regeln": regeln},
              open(ROOT / "config/farben_auto.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(bericht, open(data / "teile/plaene_auto.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(bericht)} Pläne, {len(regeln)} Regeln, {len({i for r in regeln for i in r['linien']})} Linien")


if __name__ == "__main__":
    main()
