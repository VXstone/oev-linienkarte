"""Auswertung: Halte, an denen Linien vorbeifahren, die in Wirklichkeit auf einer andern Strasse daneben fahren"""
import sys,json,collections,math,glob
sys.path.insert(0,"pipeline")
import tf2loom as t
net=t.TransitRouteNetwork.load("data/work/network.pkl");al=t.load_aliases("config/betreiber.json")
cl=t.line_clusters(net,{"tram","bus"},al)
KX,KY=76000,111000
m=lambda a,b:math.hypot((a[0]-b[0])*KX,(a[1]-b[1])*KY)
Z=collections.defaultdict(list);ST=collections.defaultdict(list)
W=.002
for rid,r in net.routes.items():
    mo=t.MODES.get(r.route_type)
    if mo not in("bus","tram") or r.geometry is None: continue
    who=t.canonical(r.operator or r.network or "ohne Betreiber",al)
    l=t.slug(f"{mo}_{who}_{(r.ref or r.name or str(rid)).strip()}")+cl.get(rid,"")
    for g in ([r.geometry] if isinstance(r.geometry,t.LineString) else r.geometry.geoms):
        c=list(g.coords)
        for a,b in zip(c,c[1:]):
            n=int(max(abs(a[0]-b[0]),abs(a[1]-b[1]))/W*2)+1
            for q in {(int((a[0]+(b[0]-a[0])*i/n)/W),int((a[1]+(b[1]-a[1])*i/n)/W)) for i in range(n+1)}: Z[q].append((l,a,b))
    for s in r.stops or []: ST[l].append((s.lon,s.lat,(s.name or "").strip()))
def dist(l,p):
    i,j=int(p[0]/W),int(p[1]/W);best=999
    for x in(i-1,i,i+1):
        for y in(j-1,j,j+1):
            for k,a,b in Z.get((x,y),()):
                if k!=l: continue
                ux,uy,vx,vy=(b[0]-a[0])*KX,(b[1]-a[1])*KY,(p[0]-a[0])*KX,(p[1]-a[1])*KY;q=ux*ux+uy*uy
                w=min(1,max(0,(ux*vx+uy*vy)/q)) if q else 0;best=min(best,math.hypot(vx-ux*w,vy-uy*w))
    return best
out=[];ges=0
for f in sorted(glob.glob("web/data/teile/*/loom.json")):
    d=f.split("/")[-2]
    if d in("seil","fernbus","flix") or d.startswith("bahn") or glob.glob(f"web/data/teile/{d}/muster.json.gz"): continue
    F=json.load(open(f))["features"];L=json.load(open(f.replace("loom","lines")))
    N={x["properties"]["id"]:x for x in F if x["geometry"]["type"]=="Point"};E=[x for x in F if x["geometry"]["type"]=="LineString" and x["properties"].get("lines")]
    an=collections.defaultdict(list)
    for e in E:
        for k in("from","to"): an[e["properties"][k]].append(e)
    strasse=lambda e:{x["id"] for x in e["properties"]["lines"] if L.get(x["id"],{}).get("mode") in("bus","tram")}
    for n,x in N.items():
        p=x["properties"];lab=p.get("station_label")
        if not lab or not an[n]: continue
        da=set().union(*(strasse(e) for e in an[n]));B=da&set(p.get("not_serving") or ());A=da-B
        if not A or not B: continue
        ges+=1;c=x["geometry"]["coordinates"]
        # wirklicher Ort des Halts je haltende Linie
        orte=[s[:2] for l in A for s in ST.get(l,()) if s[2]==lab and m(s,c)<80]
        if not orte: continue
        dA=max(min(dist(l,o) for o in orte) for l in A);B2={l:min(dist(l,o) for o in orte) for l in B}
        ab={l:v for l,v in B2.items() if v-dA>=12 and v<60}
        if not ab: continue
        # Länge des Stücks, das sie gemeinsam haben
        lang,offen,weg=0,[n],{n}
        while offen and lang<3000:
            u=offen.pop()
            for e in an[u]:
                s=strasse(e)
                if s&A and s&set(ab) and id(e) not in weg:
                    weg.add(id(e));cc=e["geometry"]["coordinates"];lang+=sum(m(q,r) for q,r in zip(cc,cc[1:]))
                    for v in(e["properties"]["from"],e["properties"]["to"]):
                        if v not in weg: weg.add(v);offen.append(v)
        nm=lambda ls:[L[l]["label"] for l in sorted(ls)]
        out.append({"teil":d,"halt":lab,"ort":c,"n":len(da),"halten":nm(A),"daneben":nm(ab),"vorbei":nm(B-set(ab)),"abstand":round(min(ab.values())),"lang":round(lang),"knoten":n,"ab":sorted(ab)})
json.dump(out,open("diag/buendel.json","w"),ensure_ascii=False)
print(ges,"Halte mit vorbeifahrenden Linien,",len(out),"davon auf einer andern Strasse")
