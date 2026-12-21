#!/usr/bin/env bash
# Spielt die ganze Kette mit einem synthetischen Netz durch.
# Erwartet: tools/transitforge (uv sync) und tools/loom/build (topo, loom) – siehe README.
set -euo pipefail
cd "$(dirname "$0")/.."
LOOM_BIN="${LOOM_BIN:-tools/loom/build}"
RUN="uv run --project tools/transitforge python"
rm -rf test/out && mkdir -p test/out
$RUN test/make_test_osm.py test/out/test.osm.pbf
$RUN pipeline/build_network.py test/out/test.osm.pbf test/out/test.pkl
$RUN pipeline/run_regions.py --network test/out/test.pkl --pbf test/out/test.osm.pbf \
     --loom-bin "$LOOM_BIN" --config test/regionen_test.json --out test/out/web --work test/out/work
python3 test/check.py test/out/web/test/loom.json || exit 1
# Abgleich mit dem Fahrplan
$RUN test/make_test_gtfs.py test/out/test.gtfs.zip
$RUN pipeline/gtfs_check.py --gtfs test/out/test.gtfs.zip --network test/out/test.pkl \
     --config test/regionen_test.json --betreiber config/betreiber.json --out test/out/web
python3 test/check_gtfs.py test/out/web/test/pruefliste.json
# Bezugsdatum nach Ablauf der Fahrplandatei (Fehler vom 21.12.2026): muss in die Gültigkeit zurückfallen
$RUN pipeline/gtfs_check.py --gtfs test/out/test.gtfs.zip --network test/out/test.pkl --datum 2031-05-01 \
     --config test/regionen_test.json --betreiber config/betreiber.json --out test/out/web2 2>&1 | grep -E "gültig|Kurse an"
python3 test/check_gtfs.py test/out/web2/test/pruefliste.json || exit 1
$RUN test/check_cluster.py || exit 1
