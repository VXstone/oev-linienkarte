import pickle,json,gzip,collections,re,math,numpy as np
DR,K,G=pickle.load(open('netz.pkl','rb'));P=np.load('P.npy');F=json.load(gzip.open('/tmp/diag/diag/flixeu.json.gz'))
TAGE=183
nb=collections.defaultdict(list)
for (x,y) in K: nb[x].append(y);nb[y].append(x)
k=lambda x,y:(x,y) if x<y else (y,x)
sig={e:frozenset(v) for e,v in K.items()}
knoten={n for n,v in nb.items() if len(v)!=2 or sig[k(n,v[0])]!=sig[k(n,v[1])]}
segs=[];done=set()
def lauf(a,b):
    p=[a,b];done.add(k(a,b))
    while p[-1] not in knoten:
        x,y=nb[p[-1]];c=x if y==p[-2] else y
        if k(p[-1],c) in done:break
        done.add(k(p[-1],c));p.append(c)
    return p
for n in knoten:
    for b in nb[n]:
        if k(n,b) not in done: segs.append(lauf(n,b))
for e in K:
    if e not in done: knoten.add(e[0]);segs.append(lauf(*e))
def simp(Q,tol):
    if len(Q)<3:return Q
    keep={0,len(Q)-1};st=[(0,len(Q)-1)]
    kx=math.cos(math.radians(Q[0][0]))
    while st:
        a,b=st.pop();ax,ay=Q[a][1]*kx,Q[a][0];dx,dy=Q[b][1]*kx-ax,Q[b][0]-ay;l=dx*dx+dy*dy;mx,mi=0,0
        for i in range(a+1,b):
            x,y=Q[i][1]*kx-ax,Q[i][0]-ay;t=min(1,max(0,(x*dx+y*dy)/l)) if l else 0;d=math.hypot(x-t*dx,y-t*dy)*111200
            if d>mx:mx,mi=d,i
        if mx>tol:keep.add(mi);st+=[(a,mi),(mi,b)]
    return [Q[i] for i in sorted(keep)]
name=lambda r:re.sub(r'^(FlixBus|FLIXTRAIN|FlixTrain)\s*','',F['routes'][r][0])
L={}
for r,st,n,sh,win,wd in F['pat']:
    l=name(r);x=L.setdefault(l,{'n':0,'lang':collections.Counter(),'typ':F['routes'][r][3],'best':(0,[]),'st':collections.Counter(),'win':0,'wd':[0]*7,'rt':collections.Counter()})
    x['n']+=n;x['win']+=win;x['wd']=[a+b for a,b in zip(x['wd'],wd)];x['lang'][re.sub(r'\s+',' ',F['routes'][r][1])]+=n
    x['best']=max(x['best'],(n*len(st)**1.5,st),key=lambda t:t[0])
    for i in st:x['st'][i]+=n
ln=sorted(L);li={l:i for i,l in enumerate(ln)};S=F['stops'];sid=sorted(S);si={i:j for j,i in enumerate(sid)}
land={'Rome':'IT','Berlin':'DE','Zagreb':'HR','Warsaw':'PL','Paris':'FR','London':'GB','Lisbon':'PT','Bucharest':'RO','Stockholm':'SE','Prague':'CZ','Madrid':'ES','Bratislava':'SK','Oslo':'NO','Kyiv':'UA','Helsinki':'FI','Copenhagen':'DK','Amsterdam':'NL','Vienna':'AT','Zurich':'CH','Brussels':'BE','Sofia':'BG','Budapest':'HU','Belgrade':'RS','Vilnius':'LT','Ljubljana':'SI','Luxembourg':'LU','Sarajevo':'BA','Chisinau':'MD','Riga':'LV','Tallinn':'EE','Istanbul':'TR','Athens':'GR','Vaduz':'LI'}
def enc(Q):
    s='';pa=pb=0
    for a,b in Q:
        a,b=round(a*1e3),round(b*1e3)
        for v in(a-pa,b-pb):
            v=(v<<1)^(v>>31) if v>=0 else ~(v<<1)
            while v>=32:s+=chr((32|v&31)+63);v>>=5
            s+=chr(v+63)
        pa,pb=a,b
    return s
sets={};seg=[]
for p in segs:
    e=k(p[0],p[1]);v=K[e];t=tuple(sorted(li[x] for x in v));i=sets.setdefault(t,len(sets))
    seg.append([enc(simp([tuple(map(float,P[n])) for n in p],90)),i,round(DR[e]/TAGE,1)])
for (a,b),v in G.items():
    t=tuple(sorted(li[x] for x in v));i=sets.setdefault(t,len(sets));seg.append([enc([a,b]),i,round(sum(v.values())/TAGE/2,1),1])
dep=collections.Counter()
for l,x in L.items():
    for i,n in x['st'].items():dep[i]+=n
out={'l':[[l,L[l]['lang'].most_common(1)[0][0],1 if L[l]['typ']=='2' else 0,round(L[l]['n']/TAGE,1),[si[i] for i in L[l]['best'][1]],[si[i] for i in L[l]['st'] if i in si],[round(v/26,1) for v in L[l]['wd']]] for l in ln],
 's':[[S[i][0].strip(),round(S[i][1],4),round(S[i][2],4),land.get(S[i][3].split('/')[-1],''),round(dep[i]/TAGE,1)] for i in sid],'m':[list(t) for t in sets],'e':seg}
# Hintergrund: Länder
bg=[]
for f in json.load(open('ne_50m_admin_0_countries.geojson'))['features']:
    g=f['geometry']
    for poly in ([g['coordinates']] if g['type']=='Polygon' else g['coordinates']):
        r=[(c[1],c[0]) for c in poly[0]]
        if any(33<a<72 and -13<b<45 for a,b in r):
            if len(r)>400 and not all(28<a<75 and -26<b<62 for a,b in r): r=[(min(74,max(27,a)),min(62,max(-26,b))) for a,b in r]
            q=simp(r[:-1]+[r[0]],1500) if len(r)>8 else r
            if len(q)>3: bg.append(enc(q))
out['g']=bg
json.dump(out,open('netz.json','w'),ensure_ascii=False,separators=(',',':'))
import os
print(len(ln),'Linien',len(sid),'Halte',len(seg),'Segmente',len(sets),'Mengen',os.path.getsize('netz.json')/1e6,'MB',len(json.dumps(seg))/1e6,len(json.dumps(out['m']))/1e6,len(json.dumps(bg))/1e6)
print([(l,L[l]['lang'].most_common(1)[0][0],round(L[l]['n']/TAGE,1)) for l in sorted(L,key=lambda l:-L[l]['n'])[:8]]);print([(out['s'][si[i]][0],round(n/TAGE)) for i,n in dep.most_common(15)])
