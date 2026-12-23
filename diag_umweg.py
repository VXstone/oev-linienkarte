import sys,json;sys.path.insert(0,'pipeline')
from transitforge import TransitRouteNetwork
from fahrplan_linien import m
import collections
n=TransitRouteNetwork.load(sys.argv[1]);c=collections.Counter();ex={}
for r in n.routes.values():
    if r.relation_id<-1e6:
        cs=list(r.geometry.coords);kum=[0]
        for a,b in zip(cs,cs[1:]):kum.append(kum[-1]+m(a,b))
        pos=0;last=None
        for s in r.stops:
            p=(s.lon,s.lat);k=[(m(p,q)+ .02*(kum[i]-kum[pos]),i) for i,q in enumerate(cs) if i>=pos and kum[i]-kum[pos]<6000]
            d,i=min(k)
            if last and kum[i]-kum[pos]>2*m(last[1],p)+250: c[last[0],s.name]+=1;ex[last[0],s.name]=(r.name[:50],round(m(last[1],p)),round(kum[i]-kum[pos]),last[1],p)
            pos=i;last=(s.name,p)
print(sum(c.values()));
for k,v in c.most_common(25):print(v,k,ex[k])
