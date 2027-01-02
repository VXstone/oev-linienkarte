import sys,json,collections
sys.path.insert(0,"pipeline")
import tf2loom as t
from einrichtung import einrichtung,als_text
net=t.TransitRouteNetwork.load("data/work/network.pkl");al=t.load_aliases("config/betreiber.json")
cl=t.line_clusters(net,{"tram","bus"},al);F=collections.defaultdict(list)
for rid,r in net.routes.items():
    if rid<-1_000_000 and isinstance(r.geometry,t.LineString):
        who=t.canonical(r.operator or r.network or "ohne Betreiber",al)
        F[t.slug(f"{t.MODES[r.route_type]}_{who}_{r.ref}")+cl.get(rid,"")].append([(round(x,6),round(y,6)) for x,y in r.geometry.coords])
out={}
for l,f in F.items():
    a,b=einrichtung(f)
    if a: out[l]=als_text(a|b)
json.dump(out,open("diag/plan.json","w"));print(len(F),"Linien aus dem Fahrplan,",len(out),"mit Richtung")
#2
