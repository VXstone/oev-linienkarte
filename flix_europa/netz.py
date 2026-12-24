"""Flix-Europanetz: Fahrwege (shapes) aus dem Flix-GTFS zu einem gemeinsamen Netz zusammenfassen, Lücken über das übrige Netz füllen."""
import numpy as np, json, gzip, collections, re, math
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree
LUECKE=12000
D='/tmp/diag/diag/'
z=np.load(D+'shapes.npz');P=z['pts']/1e5;q=np.cumsum(z['d']);off=z['off'];ks=json.load(open(D+'ks.json'));idx={k:i for i,k in enumerate(ks)}
F=json.load(gzip.open(D+'flixeu.json.gz'))
R=math.pi/180*6371000
def dist(a,b): return np.hypot((P[a,0]-P[b,0])*R,(P[a,1]-P[b,1])*R*np.cos(np.radians((P[a,0]+P[b,0])/2)))
a,b=q[:-1],q[1:];ok=np.ones(len(a),bool);ok[off[1:-1]-1]=False;a,b=a[ok],b[ok];L=dist(a,b);g=L<=LUECKE
e=np.unique(np.sort(np.stack([a[g],b[g]],1),axis=1),axis=0);e=e[e[:,0]!=e[:,1]];w=dist(e[:,0],e[:,1])
XY=np.stack([P[:,0]*R,P[:,1]*R*np.cos(np.radians(P[:,0]))],1)
imnetz=np.zeros(len(P),bool);imnetz[e.ravel()]=True;netzpkt=np.flatnonzero(imnetz);T=cKDTree(XY[netzpkt])
# Ersatz, wo Flix selber keine Strasse zeichnet: Natural Earth (gröber, darum teurer)
ne={};nk=[]
def nid(c):
    k=(round(c[1],4),round(c[0],4))
    if k not in ne: ne[k]=len(P)+len(ne)
    return ne[k]
for f in json.load(open('ne_10m_roads.geojson'))['features']:
    gg=f['geometry']
    if not gg: continue
    ferry='erry' in str(f['properties'].get('type'))
    for l in ([gg['coordinates']] if gg['type']=='LineString' else gg['coordinates']):
        if any(-11<c[0]<42 and 34<c[1]<71 for c in l):
            for x,y in zip(l,l[1:]): nk.append((nid(x),nid(y),1.3 if ferry else 1.15))
N0=len(P);P=np.vstack([P,np.array(list(ne))]);XY=np.stack([P[:,0]*R,P[:,1]*R*np.cos(np.radians(P[:,0]))],1)
nk=np.array(nk);ni=nk[:,:2].astype(int);TN=cKDTree(XY[N0:])
# Übergang Flix-Netz <-> Natural Earth: jeder NE-Punkt zum nächsten Flix-Punkt bis 2.5 km, und die Lückenenden selber
dd,jj=T.query(XY[N0:],distance_upper_bound=2500);h=np.isfinite(dd)
ue=np.stack([netzpkt[jj[h]],N0+np.flatnonzero(h)],1);uw=dd[h]*2+1500
qu=T.query_pairs(120,output_type='ndarray');qu=netzpkt[qu]      # Querverbindungen zwischen nahen Punkten (Gegenfahrbahn, Bahnhofplatz)
gl=np.unique(np.concatenate([a[~g],b[~g]]));d3,j3=TN.query(XY[gl],k=3,distance_upper_bound=15000)
g3=[(gl[i],N0+j3[i,k],d3[i,k]*2+1500) for i in range(len(gl)) for k in range(3) if np.isfinite(d3[i,k])]
ee=np.vstack([e,qu,ni,ue,np.array([x[:2] for x in g3],int)]);ww=np.concatenate([w,dist(qu[:,0],qu[:,1])*2+150,dist(ni[:,0],ni[:,1])*nk[:,2]+1,uw,[x[2] for x in g3]]);ee=np.sort(ee,1)
imnetz=np.append(imnetz,np.zeros(len(ne),bool));imnetz[gl]=True
o=np.lexsort((ww,ee[:,1],ee[:,0]));ee,ww=ee[o],ww[o];k=np.ones(len(ee),bool);k[1:]=(ee[1:]!=ee[:-1]).any(1);ee,ww=ee[k],ww[k]
G=coo_matrix((ww,(ee[:,0],ee[:,1])),shape=(len(P),)*2).tocsr()
cache={}
def andocken(i,pos=None):
    if pos is None and imnetz[i]: return i
    d,j=T.query(XY[i] if pos is None else pos,distance_upper_bound=4000)
    if not np.isfinite(d):
        d,j=TN.query(XY[i] if pos is None else pos,distance_upper_bound=15000);return N0+j if np.isfinite(d) else None
    return netzpkt[j] if np.isfinite(d) else None
def plane(paare):
    nach=collections.defaultdict(set)
    for x,y in paare:
        if x is not None and y is not None and (x,y) not in cache: nach[x].add(y)
    for n,(x,ys) in enumerate(nach.items()):
        lim=max(float(dist(x,y)) for y in ys)*2.8+90000
        d,pr=dijkstra(G,directed=False,indices=x,return_predecessors=True,limit=lim)
        for y in ys:
            if np.isfinite(d[y]):
                p=[y]
                while p[-1]!=x:p.append(pr[p[-1]])
                pp=np.array(p);cache[x,y]=[int(v) for v in p[::-1]] if float(dist(pp[:-1],pp[1:]).sum())<2.1*float(dist(x,y))+50000 else None
            else: cache[x,y]=None
S=F['stops'];sxy={i:np.array([s[1]*R,s[2]*R*math.cos(math.radians(s[1]))]) for i,s in S.items()}
# Teilstücke, bei denen der gelieferte Fahrweg einen Halt gar nicht berührt: von Halt zu Halt führen
def luecken_halte(st,sh):
    s=q[off[idx[sh]]:off[idx[sh]+1]];l=dist(s[:-1],s[1:]);best={}
    # nur Punkte zählen, die an einem echten Stück hängen
    echt=np.zeros(len(s),bool);echt[:-1]|=l<=LUECKE;echt[1:]|=l<=LUECKE
    if not echt.any():return [(x,y) for x,y in zip(st,st[1:]) if x in sxy and y in sxy],True
    A=P[s];wo={};pos=0;kum=np.concatenate([[0],np.cumsum(l>LUECKE)])
    for i in st:
        if i not in S: continue
        d=np.hypot((A[:,0]-S[i][1])*111.2,(A[:,1]-S[i][2])*111.2*math.cos(math.radians(S[i][1])));d[~echt]=999;d[:pos]=999
        j=int(np.argmin(d));wo[i]=j if d[j]<6 else None
        if d[j]<6: pos=j
    ganz=[i for i in s[[0,-1]]]
    out=[]
    for x,y in zip(st,st[1:]):
        if x in sxy and y in sxy and (wo[x] is None or wo[y] is None or kum[wo[x]]!=kum[wo[y]]):   # Halt nicht berührt oder Lücke dazwischen
            out.append((x,y))
    return out,False
extra={}
# 1. alle nötigen Lücken sammeln
wege={};bed=set()
for r,st,n,sh,_,_ in F['pat']:
    if sh in idx:
        extra[st if isinstance(st,tuple) else tuple(st),sh],leer=luecken_halte(st,sh)
        for x,y in extra[tuple(st),sh]: bed.add((andocken(None,sxy[x]),andocken(None,sxy[y])))
        s=q[off[idx[sh]]:off[idx[sh]+1]]
        l=dist(s[:-1],s[1:])
    else:
        for x,y in zip(st,st[1:]):
            if x in sxy and y in sxy: bed.add((andocken(None,sxy[x]),andocken(None,sxy[y])))
print('Halt-zu-Halt',sum(map(len,extra.values())));plane(bed);print('Lücken',len(bed),'gefüllt',sum(v is not None for v in cache.values()))
# 2. Kurse je Kante
kante=collections.defaultdict(lambda:collections.Counter());ger=collections.defaultdict(collections.Counter)
name=lambda r:re.sub(r'^(FlixBus|FLIXTRAIN|FlixTrain)\s*','',F['routes'][r][0])
kmg=kmo=0
richt=collections.Counter()
def geh(p,l,n):
    global kmg
    for x,y in zip(p,p[1:]):
        richt[x,y]+=n
        if x!=y: kante[(x,y) if x<y else (y,x)][l]+=n
for r,st,n,sh,_,_ in F['pat']:
    l=name(r)
    def gerade(x,y):
        ger[tuple(sorted((x,y)))][l]+=n
    if sh in idx:
        s=[int(v) for v in q[off[idx[sh]]:off[idx[sh]+1]]]
        for x,y in zip(s,s[1:]):
            dd=float(dist(x,y))
            if dd<=LUECKE: geh([x,y],l,n)
    for x,y in (extra[tuple(st),sh] if sh in idx else [(x,y) for x,y in zip(st,st[1:]) if x in sxy and y in sxy]):
        if True:
            if True:
                c=cache.get((andocken(None,sxy[x]),andocken(None,sxy[y])))
                dd=float(np.hypot(*(sxy[x]-sxy[y])))
                if c: geh(c,l,n);kmg+=dd*n
                else: gerade((round(S[x][1],3),round(S[x][2],3)),(round(S[y][1],3),round(S[y][2],3)));kmo+=dd*n
np.save('P.npy',P);print('NE-Anteil',sum(k[1]>=N0 for k in kante),'km*Kurse gerade/gefüllt',kmo/1e9,kmg/1e9);print('Kanten',len(kante),'Geraden',len(ger));print(sorted(((round(math.hypot((k[0][0]-k[1][0])*111,(k[0][1]-k[1][1])*70)),k,list(v)[:4]) for k,v in ger.items()),reverse=True)[:14] or [ (k,dict(v)) for k,v in list(ger.items())[:12]])
import pickle;pickle.dump(({k:max(richt[k],richt[k[1],k[0]]) for k in kante},dict((k,dict(v)) for k,v in kante.items()),dict((k,dict(v)) for k,v in ger.items())),open('netz.pkl','wb'))
