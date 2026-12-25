import re, json, requests, subprocess, sys
s = requests.Session(); s.headers.update({"User-Agent": "Mozilla/5.0"}); B = "https://www.cciss.it/nap/mmtis/public"
def seite(u):
    t = s.get(B + u, timeout=60).text
    m = re.search(r'__NEXT_DATA__" type="application/json"[^>]*>(.*?)</script>', t, re.S)
    return t, (json.loads(m[1])["props"]["pageProps"] if m else {})
ds = {}
def such(o):
    if isinstance(o, dict):
        if o.get("type") == "Dataset" and "objectId" in o: ds[o["objectId"]] = o.get("name")
        for v in o.values(): such(v)
    elif isinstance(o, list):
        for v in o: such(v)
t, d = seite("/en/catalog/Dataset"); r = d["searchResults"]; print({k: (v if not isinstance(v, (list, dict)) else type(v).__name__ + str(len(v))) for k, v in r.items()} if isinstance(r, dict) else type(r))
print(sorted(set(re.findall(r'href="([^"]*(?:page|offset|from|start)[^"]*)"', t)))[:10])
such(d)
for p in ("page", "pageNumber", "p", "offset", "pageIndex"):
    for n in range(1, 9):
        v = len(ds); d = seite(f"/en/catalog/Dataset?{p}={n * 10 if p == 'offset' else n}")[1]; such(d)
        if n == 2 and len(ds) == 10: break
    print(p, len(ds))
    if len(ds) > 15: break
for i in range(1, 1): pass
print(len(ds), {k: v for k, v in ds.items()})
for i, n in list(ds.items()):
    if n == "?" or re.search("piemont|aosta|vda|valle d", str(n), re.I):
        t, d = seite(f"/en/catalog/Dataset/{i}"); n = d.get("entityData", {}).get("name"); ids = sorted(set(re.findall(r"blob/Asset/(\d+)/checkedResource", t)))
        print("DS", i, n, ids[:80])
        if re.search("piemont|aosta", str(n), re.I):
            for a in ids:
                d = seite(f"/en/catalog/Asset/{a}")[1]["entityData"]; print("   A", a, d["name"], d["lastModificationDate"][:10], flush=True)
                if re.search(r"VCO|SAF|COMAZZI|PIRAZZI|BARANZELLI|SVAP|ARRIVA|VITA|SAVDA|STN|NOVARESI", d["name"], re.I):
                    r = s.get(f"{B}/api/v1/download/blob/Asset/{a}/checkedResource", timeout=120); open("/tmp/x.gz", "wb").write(r.content)
                    x = subprocess.run([sys.executable, "netex_gtfs.py", "/tmp/x.gz", f"diag/n{a}.zip"], capture_output=True, text=True); print("     ", r.status_code, len(r.content), x.stdout.strip(), x.stderr[-150:])
0 and requests.get("https://proxy.busone.app/aosta/readme", headers={"User-Agent": "Mozilla/5.0"}).text
0 and print([l for l in t.splitlines() if re.search("licen|riuso|attribu|CC", l, re.I)][:12])
