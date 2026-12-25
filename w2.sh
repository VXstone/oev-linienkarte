for k in asf aosta piemonte; do echo "== $k"; curl -sL -A Mozilla/5.0 https://proxy.busone.app/$k/readme | sed 's/<[^>]*>//g' | grep -v '^\s*$' | head -c 2500; echo; done
curl -fsSL -o diag/piemonte.zip https://proxy.busone.app/piemonte/gtfs.zip
curl -fsSL -A Mozilla/5.0 -o /tmp/a.gz https://www.cciss.it/nap/mmtis/public/api/v1/download/blob/Asset/131116/checkedResource && python3 netex_gtfs.py /tmp/a.gz diag/amsc.zip
