import csv,io,zipfile,json,collections,datetime as dt
z=zipfile.ZipFile('/tmp/flix.zip');r=lambda n:csv.DictReader(io.TextIOWrapper(z.open(n),'utf-8-sig')) if n in z.namelist() else []
print(z.namelist());S={s['stop_id']:(s['stop_name'],float(s['stop_lat']),float(s['stop_lon']),s.get('stop_timezone','')) for s in r('stops.txt') if s['stop_lat']}
inn={i for i,s in S.items() if 45.6<s[1]<47.95 and 5.8<s[2]<10.7}
seq=collections.defaultdict(list)
for x in r('stop_times.txt'): seq[x['trip_id']].append((int(x['stop_sequence']),x['stop_id']))
R={x['route_id']:x for x in r('routes.txt')}
D=collections.defaultdict(set);W=['monday','tuesday','wednesday','thursday','friday','saturday','sunday']
p=lambda s:dt.datetime.strptime(s,'%Y%m%d').date()
for c in r('calendar.txt'):
    a,b=p(c['start_date']),p(c['end_date'])
    while a<=b:
        if c[W[a.weekday()]]=='1':D[c['service_id']].add(a)
        a+=dt.timedelta(1)
for c in r('calendar_dates.txt'):
    (D[c['service_id']].add if c['exception_type']=='1' else D[c['service_id']].discard)(p(c['date']))
al=[d for v in D.values() for d in v];print('gueltig',min(al),max(al))
for f in r('feed_info.txt'):print(f)
pat=collections.defaultdict(set);dir_=collections.Counter()
for t in r('trips.txt'):
    s=[i for _,i in sorted(seq[t['trip_id']])]
    if any(i in inn for i in s):
        k=(R[t['route_id']]['route_short_name'],R[t['route_id']].get('route_long_name',''),t['route_id'],tuple(s))
        pat[k]|={(d.isoformat()) for d in D[t['service_id']]}
json.dump([[*k[:3],[S.get(i,(i,0,0,''))for i in k[3]],sorted(v)] for k,v in pat.items()],open('diag/flix.json','w'),ensure_ascii=False)
