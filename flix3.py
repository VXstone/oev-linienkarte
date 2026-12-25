"""Flix-GTFS auf die Linien mit Halt in der Schweiz kürzen (Entwicklung von pipeline/flix.py)"""
import csv,io,zipfile,subprocess
subprocess.run(['curl','-fsSL','--retry','3','-o','/tmp/flix.zip','https://gtfs.gis.flix.tech/gtfs_generic_eu.zip'],check=True)
z=zipfile.ZipFile('/tmp/flix.zip');r=lambda n:csv.DictReader(io.TextIOWrapper(z.open(n),'utf-8-sig'))
print([(i.filename,i.file_size) for i in z.infolist()])
S={s['stop_id'] for s in r('stops.txt') if s.get('stop_timezone')=='Europe/Zurich'};print('CH-Halte',len(S))
T={x['trip_id'] for x in r('stop_times.txt') if x['stop_id'] in S}
tr=[t for t in r('trips.txt') if t['trip_id'] in T]
R={t['route_id'] for t in tr};tr=[t for t in r('trips.txt') if t['route_id'] in R]
T={t['trip_id'] for t in tr};V={t['service_id'] for t in tr};H={t.get('shape_id') for t in tr}
st=[x for x in r('stop_times.txt') if x['trip_id'] in T];SS={x['stop_id'] for x in st}
f={'routes.txt':lambda x:x['route_id'] in R,'trips.txt':lambda x:x['trip_id'] in T,'stop_times.txt':lambda x:x['trip_id'] in T,'calendar.txt':lambda x:x['service_id'] in V,'calendar_dates.txt':lambda x:x['service_id'] in V,'stops.txt':lambda x:x['stop_id'] in SS,'shapes.txt':lambda x:x['shape_id'] in H and 45<float(x['shape_pt_lat'])<48.6 and 5<float(x['shape_pt_lon'])<11.5,'agency.txt':lambda x:True}
o=zipfile.ZipFile('diag/flix_ch.zip','w',zipfile.ZIP_DEFLATED,compresslevel=9)
for n,g in f.items():
    if n not in z.namelist():print('fehlt',n);continue
    q=r(n);b=io.StringIO();w=csv.DictWriter(b,q.fieldnames);w.writeheader();k=0
    for x in q:
        if g(x):w.writerow(x);k+=1
    o.writestr(n,b.getvalue());print(n,k)
o.close()
