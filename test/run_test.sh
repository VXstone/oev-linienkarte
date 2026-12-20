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
python3 test/check.py test/out/web/test/loom.json
