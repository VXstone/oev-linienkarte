import re, json, requests
H = {"User-Agent": "Mozilla/5.0"}; B = "https://www.cciss.it"
s = requests.Session(); s.headers.update(H)
for u in ["/nap/mmtis/public/en/catalog/Dataset/5486", "/nap/mmtis/public/en/catalog/Asset/131947"]:
    t = s.get(B + u, timeout=30).text
    m = re.search(r'__NEXT_DATA__" type="application/json"[^>]*>(.*?)</script>', t, re.S)
    print(u, len(t), m and m[1][:6000]); print(sorted(set(re.findall(r'href="([^"]+)"', t)))[:60])
    js = re.findall(r'src="(/nap/mmtis/public/_next/static/chunks/pages/[^"]+)"', t) + re.findall(r'src="(/nap/mmtis/public/_next/static/chunks/[0-9]+-[^"]+)"', t)
    if "5486" in u:
        for j in js:
            x = s.get(B + j, timeout=30).text
            print(j, len(x), sorted(set(re.findall(r'["`](/?[A-Za-z0-9_/${}.\-]*(?:api|download|distribution|public)[A-Za-z0-9_/${}.\-?=&]*)["`]', x)))[:50])
