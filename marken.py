"""Startseiten der Verkehrsbetriebe: Logo und Leitfarbe ansehen (robots.txt wird beachtet)"""
import requests,re,json,urllib.robotparser as rp,collections,concurrent.futures as cf
from urllib.parse import urljoin,urlparse
UA='Mozilla/5.0 (oev-linienkarte; github.com/VXstone/oev-linienkarte)'
U=dict(l.split() for l in open('marken.txt') if l.strip())
def eins(kv):
    k,u=kv;e={'url':u}
    try:
        p=urlparse(u);q=rp.RobotFileParser();b=requests.get(f'{p.scheme}://{p.netloc}/robots.txt',headers={'User-Agent':UA},timeout=20)
        q.parse(b.text.splitlines() if b.ok and '<html' not in b.text[:300].lower() else [])
        if not q.can_fetch('oev-linienkarte',u):e['robots']='verboten';return k,e
        r=requests.get(u,headers={'User-Agent':UA},timeout=30);h=r.text;e['status']=r.status_code;e['endurl']=r.url
        e['titel']=(re.findall(r'<title[^>]*>(.*?)</title>',h,re.S|re.I) or [''])[0].strip()[:90]
        e['theme']=re.findall(r'<meta[^>]*theme-color[^>]*>',h,re.I)[:2]
        css=h
        for c in re.findall(r'<link[^>]+href=["\']([^"\']+\.css[^"\']*)',h,re.I)[:10]:
            try:css+=requests.get(urljoin(r.url,c.replace('&amp;','&')),headers={'User-Agent':UA},timeout=20).text[:900000]
            except Exception:pass
        n=collections.Counter()
        for x in re.findall(r'#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b',css):
            x=x.lower();x=x if len(x)==6 else ''.join(c*2 for c in x);v=[int(x[i:i+2],16) for i in(0,2,4)]
            if max(v)-min(v)>60:n[x]+=1
        e['css']=n.most_common(10)
        img=[m for m in re.findall(r'<img[^>]+>',h,re.I) if re.search('logo',m,re.I)]+re.findall(r'<img[^>]+>',h,re.I)[:2]
        src=[]
        for m in img[:5]:
            s=re.findall(r'\b(?:data-src|data-lazy-src|src)=["\']([^"\']+)',m)
            src+=[x for x in s if not x.startswith('data:')][:1]
        src+=re.findall(r'<link[^>]+rel=["\'](?:apple-touch-icon|icon|shortcut icon)[^>]+href=["\']([^"\']+)',h,re.I)[:2]
        e['logos']=[]
        for i,s in enumerate(dict.fromkeys(src)):
            try:
                b=requests.get(urljoin(r.url,s.replace('&amp;','&')),headers={'User-Agent':UA},timeout=20)
                if b.ok and len(b.content)<600000:
                    t='svg' if b'<svg' in b.content[:3000] else (b.headers.get('content-type','').split('/')[-1].split(';')[0] or 'bin')
                    f=f'diag/logo/{k}_{i}.{t}';open(f,'wb').write(b.content);e['logos'].append(f)
            except Exception:pass
    except Exception as x:e['fehler']=repr(x)[:150]
    return k,e
import os;os.makedirs('diag/logo',exist_ok=True)
E=dict(cf.ThreadPoolExecutor(12).map(eins,U.items()));json.dump(E,open('diag/marken.json','w'),ensure_ascii=False,indent=1)
for k,e in E.items():print(k,e.get('status'),e.get('titel'),e.get('robots',''),e.get('fehler',''),len(e.get('logos',[])))
