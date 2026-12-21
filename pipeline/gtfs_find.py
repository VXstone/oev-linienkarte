"""Neueste GTFS-Datei des Schweizer Fahrplans finden (CKAN-Schnittstelle von opendata.swiss).

Gibt die Download-Adresse aus; Protokoll auf stderr.
Sucht alle Datensätze «…-JJJJ-gtfs…» und nimmt den mit dem höchsten Fahrplanjahr,
darin die neueste ZIP-Datei. Fallback: feste Namen fahrplan-/timetable-JJJJ-gtfs2020."""
import json, re, sys, urllib.request, urllib.parse
UA = {"User-Agent": "oev-linienkarte (github.com/VXstone/oev-linienkarte)"}
BASES = ["https://ckan.opendata.swiss", "https://opendata.swiss", "https://data.opentransportdata.swiss",
         "https://opentransportdata.swiss"]


def get(url):
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))


def zips(pkg):
    res = [r for r in pkg.get("resources", []) if str(r.get("url", "")).lower().endswith(".zip")]
    res.sort(key=lambda r: (r.get("created") or "", r.get("url")), reverse=True)
    return res


for base in BASES:
    # 1) Suche: alle GTFS-Fahrplan-Datensätze, höchstes Jahr zuerst
    try:
        d = get(f"{base}/api/3/action/package_search?" + urllib.parse.urlencode({"q": "gtfs", "rows": 200}))
        cands = []
        for p in d["result"]["results"]:
            m = re.search(r"(20\d\d)", p.get("name", ""))
            if m and "gtfs" in p["name"].lower() and zips(p):
                cands.append((int(m.group(1)), "fahrplan" in p["name"] or "timetable" in p["name"], p))
        print(f"Suche {base}: {[c[2]['name'] for c in cands]}", file=sys.stderr)
        cands.sort(key=lambda c: (c[0], c[1]), reverse=True)
        if cands:
            r = zips(cands[0][2])[0]
            print(f"OK {cands[0][2]['name']}: neueste {r['url']}", file=sys.stderr)
            print(r["url"])
            sys.exit(0)
    except Exception as e:
        print(f"-- Suche {base}: {e}", file=sys.stderr)
    # 2) feste Namen
    for ds in [f"{k}-{y}-gtfs2020" for y in (2027, 2026) for k in ("fahrplan", "timetable")]:
        url = f"{base}/api/3/action/package_show?id={ds}"
        try:
            res = zips(get(url)["result"])
            print(f"OK {url}: {len(res)} ZIP, neueste {res[0]['url']}", file=sys.stderr)
            print(res[0]["url"])
            sys.exit(0)
        except Exception as e:
            print(f"-- {url}: {e}", file=sys.stderr)
sys.exit(1)
