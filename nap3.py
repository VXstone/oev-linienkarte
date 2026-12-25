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
for u in ["/en/catalog", "/en/catalog/Dataset", "/en/catalog/Organisation", "/en"]:
    try:
        t, d = seite(u); such(d); print(u, len(t), list(d), sorted(set(re.findall(r'catalog/(?:Dataset|Organisation)[^"\\]*', t)))[:80])
        for i in set(re.findall(r'catalog/Dataset/(\d+)', t)): ds.setdefault(int(i), "?")
    except Exception as x: print(u, repr(x)[:100])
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
t = requests.get("https://proxy.busone.app/aosta/readme", headers={"User-Agent": "Mozilla/5.0"}).text
print([l for l in t.splitlines() if re.search("licen|riuso|attribu|CC", l, re.I)][:12])
