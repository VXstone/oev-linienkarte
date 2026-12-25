import requests, subprocess, sys
for n, a in dict(vda=1425976, novara=218687).items():
    r = requests.get(f"https://www.cciss.it/nap/mmtis/public/api/v1/download/blob/Asset/{a}/checkedResource", headers={"User-Agent": "Mozilla/5.0"}, timeout=200); open(f"diag/{n}.xml.gz", "wb").write(r.content)
    x = subprocess.run([sys.executable, "netex_gtfs.py", f"diag/{n}.xml.gz", f"diag/{n}.zip"], capture_output=True, text=True); print(n, r.status_code, len(r.content), x.stdout, x.stderr[-400:])
