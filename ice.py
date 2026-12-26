import csv,io,zipfile,sys,collections
z=zipfile.ZipFile(sys.argv[1]);r=lambda n:csv.DictReader(io.TextIOWrapper(z.open(n),'utf-8-sig'))
A={a['agency_id']:a['agency_name'] for a in r('agency.txt')}
R={x['route_id']:x for x in r('routes.txt') if x['route_short_name'].strip() in('ICE','EC','EN','NJ','RJX','RJ','ECE','TGV')}
print(next(iter(R.values())))
T={t['trip_id']:t for t in r('trips.txt') if t['route_id'] in R};print(next(iter(T.values())))
print(sorted({x for x in next(r('stop_times.txt'))}))
C={c['service_id']:c for c in r('calendar.txt')};D=collections.Counter(c['service_id'] for c in r('calendar_dates.txt') if c['exception_type']=='1')
S={s['stop_id']:s['stop_name'] for s in r('stops.txt')};st=collections.defaultdict(list)
for x in r('stop_times.txt'):
    if x['trip_id'] in T:st[x['trip_id']].append((int(x['stop_sequence']),x['departure_time'],S[x['stop_id']],x.get('stop_headsign','')))
c=collections.Counter()
for i,t in T.items():
    s=sorted(st[i]);c[R[t['route_id']]['route_short_name'],t.get('trip_short_name'),t.get('trip_headsign'),s[0][1],s[0][2],s[-1][2],s[0][3]]+=D[t['service_id']]
for k,v in sorted(c.items()):print(v,*k,sep=' | ')
