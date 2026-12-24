import re, json, requests, gzip
s = requests.Session(); s.headers.update({"User-Agent": "Mozilla/5.0"}); B = "https://www.cciss.it/nap/mmtis/public"
t = s.get(B + "/en/catalog/Dataset/5486", timeout=30).text
ids = sorted(set(re.findall(r"blob/Asset/(\d+)/checkedResource", t)), key=int)
for i in ids:
    a = s.get(f"{B}/en/catalog/Asset/{i}", timeout=30).text
    d = json.loads(re.search(r'__NEXT_DATA__" type="application/json"[^>]*>(.*?)</script>', a, re.S)[1])["props"]["pageProps"]["entityData"]
    at = {x["name"]: x.get("value") for x in d["attributes"]}
    q = lambda v: v.get("translations", {}).get("en") or v.get("en") or v.get("value") if isinstance(v, dict) else v
    print(i, d["name"], d["lastModificationDate"][:10], {k: q(v) for k, v in at.items() if re.search("licen|contract|condition|use", k, re.I)}, (q(at.get("description")) or "")[:110].replace("\n", " "), flush=True)
    if re.search("STPS|PEREGO|GIANOLINI|SILVESTRI|ASL|LIVIGNO|ASF|LECCO|SONDRIO", d["name"], re.I):
        r = s.get(f"{B}/api/v1/download/blob/Asset/{i}/checkedResource", timeout=120)
        print("   ", r.status_code, len(r.content), r.headers.get("content-disposition"), r.headers.get("content-type"))
        if r.ok and len(r.content) < 45e6: open(f"diag/{i}.xml.gz", "wb").write(r.content)
