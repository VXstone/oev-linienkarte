import csv,io,zipfile,json,collections,datetime as dt,math,gzip
z=zipfile.ZipFile('/tmp/flix.zip');r=lambda n:csv.DictReader(io.TextIOWrapper(z.open(n),'utf-8-sig'))
S={s['stop_id']:(s['stop_name'],round(float(s['stop_lat']),5),round(float(s['stop_lon']),5),s.get('stop_timezone','')) for s in r('stops.txt') if s['stop_lat']}
A={a['agency_id']:a['agency_name'] for a in r('agency.txt')}
R={x['route_id']:x for x in r('routes.txt')};print(next(iter(R.values())),A)
W=['monday','tuesday','wednesday','thursday','friday','saturday','sunday'];p=lambda s:dt.datetime.strptime(s,'%Y%m%d').date()
D=collections.defaultdict(set)
for c in r('calendar.txt'):
    a,b=p(c['start_date']),p(c['end_date'])
    while a<=b:
        if c[W[a.weekday()]]=='1':D[c['service_id']].add(a)
        a+=dt.timedelta(1)
for c in r('calendar_dates.txt'):
    (D[c['service_id']].add if c['exception_type']=='1' else D[c['service_id']].discard)(p(c['date']))
seq=collections.defaultdict(list)
for x in r('stop_times.txt'): seq[x['trip_id']].append((int(x['stop_sequence']),x['stop_id'],x['departure_time']))
pat=collections.defaultdict(lambda:[0,collections.Counter(),0,collections.Counter()]);nos=0
for t in r('trips.txt'):
    q=sorted(seq[t['trip_id']]);k=(t['route_id'],tuple(i for _,i,_ in q));n=len(D[t['service_id']]);x=pat[k];x[0]+=n
    sh=t.get('shape_id','');nos+=not sh;x[1][sh]+=n
    x[2]+=sum(d.month in(12,1,2,3) for d in D[t['service_id']])
    for d in D[t['service_id']]:x[3][d.weekday()]+=1
need={x[1].most_common(1)[0][0] for x in pat.values() if x[0]}
sh=collections.defaultdict(list)
for s in r('shapes.txt'):
    if s['shape_id'] in need: sh[s['shape_id']].append((int(s['shape_pt_sequence']),float(s['shape_pt_lat']),float(s['shape_pt_lon'])))
print('Muster',len(pat),'Fahrten ohne shape',nos,'shapes',len(sh))
m=lambda a,b:math.hypot((a[0]-b[0])*111200,(a[1]-b[1])*111200*math.cos(math.radians(a[0])))
gl=[];pn=[];pts=collections.Counter()
def simp(P,tol):
    keep=[0,len(P)-1];st=[(0,len(P)-1)]
    while st:
        a,b=st.pop();kx=math.cos(math.radians(P[a][0]));ax,ay=P[a][1]*kx,P[a][0];dx,dy=P[b][1]*kx-ax,P[b][0]-ay;L=dx*dx+dy*dy;mx,mi=0,None
        for i in range(a+1,b):
            x,y=P[i][1]*kx-ax,P[i][0]-ay;t=min(1,max(0,(x*dx+y*dy)/L)) if L else 0;d=math.hypot(x-t*dx,y-t*dy)*111200
            if d>mx:mx,mi=d,i
        if mx>tol:keep.append(mi);st+=[(a,mi),(mi,b)]
    return [P[i] for i in sorted(keep)]
out={}
for k,v in sh.items():
    P=[(a,b) for _,a,b in sorted(v)];pn.append(len(P));L=[m(a,b) for a,b in zip(P,P[1:])];gl.append(sum(L)/max(1,len(L)))
    pts.update(set(P));out[k]=[[round(a,5),round(b,5)] for a,b in P]
pn.sort();gl.sort();print('Punkte je shape median',pn[len(pn)//2],'max',pn[-1],'mittlerer Punktabstand m median',gl[len(gl)//2],'90%',gl[len(gl)*9//10])
print('Punkte gesamt',sum(pn),'verschiedene',len(pts),'mehrfach genutzt',sum(c>1 for c in pts.values()))
import array
uid={};seqs={}
for k,P in out.items():
    q=[];
    for a,b in P:
        t=(round(a*1e5),round(b*1e5));i=uid.setdefault(t,len(uid))
        if not q or q[-1]!=i:q.append(i)
    seqs[k]=q
fl=[x for t in uid for x in t];ks=list(seqs)
import numpy as np
np.savez_compressed('diag/shapes.npz',pts=np.array(fl,dtype=np.int32).reshape(-1,2),off=np.cumsum([0]+[len(seqs[k]) for k in ks]),d=np.diff(np.concatenate([np.array(seqs[k],dtype=np.int32) for k in ks]),prepend=0).astype(np.int32))
json.dump(ks,open('diag/ks.json','w'))
use={s for k in pat for s in k[1]}
json.dump({'stops':{i:S[i] for i in use if i in S},'routes':{i:[x['route_short_name'],x['route_long_name'],A.get(x['agency_id'],''),x['route_type'],x.get('route_color','')] for i,x in R.items()},
 'pat':[[k[0],k[1],x[0],x[1].most_common(1)[0][0],x[2],[x[3][i] for i in range(7)]] for k,x in pat.items() if x[0]]},gzip.open('diag/flixeu.json.gz','wt'),ensure_ascii=False,separators=(',',':'))
