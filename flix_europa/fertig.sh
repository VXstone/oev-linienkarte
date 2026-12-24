python3 - <<'P'
h=open('karte.html').read();d=open('netz.json').read().replace('</','<\\/')
open('Flix-Netz Europa.html','w').write(h.replace('/*DATEN*/0',d,1))
P
