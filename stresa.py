import csv,io,zipfile,sys,collections,datetime as dt
z=zipfile.ZipFile(sys.argv[1]);r=lambda n:csv.DictReader(io.TextIOWrapper(z.open(n),'utf-8-sig'))
N={s['stop_id']:s['stop_name'] for s in r('stops.txt')}
R={x['route_id']:(x['route_short_name'],x['route_desc']) for x in r('routes.txt') if x['route_type'][:1]=='1' and len(x['route_type'])==3 or x['route_type']=='2'}
T={t['trip_id']:t for t in r('trips.txt') if t['route_id'] in R}
S=collections.defaultdict(list)
for x in r('stop_times.txt'):
    if x['trip_id'] in T:S[x['trip_id']].append((int(x['stop_sequence']),N[x['stop_id']]))
d=lambda s:dt.date(int(s[:4]),int(s[4:6]),int(s[6:]))
W=('monday','tuesday','wednesday','thursday','friday','saturday','sunday')
tage=collections.defaultdict(set)
for c in r('calendar.txt'):
    a,b=d(c['start_date']),d(c['end_date'])
    while a<=b:
        if c[W[a.weekday()]]=='1':tage[c['service_id']].add(a)
        a+=dt.timedelta(1)
for c in r('calendar_dates.txt'):
    (tage[c['service_id']].add if c['exception_type']=='1' else tage[c['service_id']].discard)(d(c['date']))
Z=collections.defaultdict(collections.Counter)
for t,s in S.items():
    n=[x for _,x in sorted(s)]
    if 'Domodossola' in str(n):
        o='Stresa/Milano' if any(k in y for y in n for k in('Stresa','Milano','Arona','Gallarate')) else 'bis Domo'
        for q in tage[T[t]['service_id']]:Z[o][q.isocalendar()[:2]]+=1
        if o!='bis Domo':Z['zug '+str(R[T[t]['route_id']])+T[t].get('trip_short_name','')]['tage']+=len(tage[T[t]['service_id']])
for k,v in Z.items():print(k,sorted(v.items()) if not k.startswith('zug') else v)
print(min(min(v) for v in tage.values() if v),max(max(v) for v in tage.values() if v))
# Züge: je Linie und Abschnitt Kurse je Woche -> lange Unterbrüche
P=collections.defaultdict(collections.Counter)
for t,s in S.items():
    n=[x for _,x in sorted(s)];ro=R[T[t]['route_id']]
    for q in tage[T[t]['service_id']]:
        w=q.isocalendar()[:2]
        for a,b in zip(n,n[1:]):P[ro[1],a,b][w]+=1
ws=sorted({w for v in P.values() for w in v})
print(ws)
for k,v in sorted(P.items()):
    m=sorted(v[w] for w in ws)[-3:][0];nul=[w for w in ws[1:-1] if v[w]<.15*m]
    if m>=30 and len(nul)>=4:print(*k,'max',m,'fehlt Wochen',len(nul),[f'{y%100}-{w}' for y,w in nul][:40])
