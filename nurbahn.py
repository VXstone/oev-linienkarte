import glob,shutil
from transitforge import TransitRouteNetwork as N
n=N.load('data/work/network.pkl');print({r.route_type for r in n.routes.values()})
N(routes={k:r for k,r in n.routes.items() if r.route_type not in('bus','trolleybus','tram','ferry','coach','minibus')}).save('diag/bahn.pkl')
for f in glob.glob('data/work/network*'):
    if not f.endswith('.pkl'):shutil.copy(f,'diag/')
