#!/usr/bin/env bash
# Starts a throwaway cluster on spare ports, runs the example client against it,
# and cleans up. Nothing is written outside a temp folder.
#
#   ASTROND=/path/to/astrond ./smoke-test.sh
#
# Needs: astrond, mongod and Python with Panda3D (its "direct" package).
set -euo pipefail

ASTROND="${ASTROND:-astrond}"
HERE="$(cd "$(dirname "$0")" && pwd)"
TMP="$(mktemp -d /tmp/hello-cluster.XXXXXX)"
MD_PORT=47199 CA_PORT=47198 MONGO_PORT=47017
PIDS=()

cleanup() {
  for pid in "${PIDS[@]:-}"; do kill "$pid" 2>/dev/null || true; done
  sleep 1
  echo "logs are in $TMP"
}
trap cleanup EXIT

# Copy the example and move it onto the spare ports.
cp -r "$HERE" "$TMP/run" && rm -f "$TMP/run/smoke-test.sh"
cd "$TMP/run"
sed -i "s/7199/$MD_PORT/; s/7198/$CA_PORT/; s#27017/hello#$MONGO_PORT/hello_smoke#" astrond.yml
sed -i "s/7199/$MD_PORT/; s/7198/$CA_PORT/" ud.py ai.py client.py
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"

mkdir "$TMP/db"
mongod --port "$MONGO_PORT" --bind_ip 127.0.0.1 --dbpath "$TMP/db" \
       --logpath "$TMP/mongod.log" --fork >/dev/null
PIDS+=("$(pgrep -f "mongod --port $MONGO_PORT" | head -1)")

"$ASTROND" -b -L "$TMP/astrond.log" astrond.yml >"$TMP/astrond.out" 2>&1 &
PIDS+=($!)
sleep 2
python3 ud.py >"$TMP/ud.out" 2>&1 &
PIDS+=($!)
python3 ai.py >"$TMP/ai.out" 2>&1 &
PIDS+=($!)
sleep 5

if timeout 40 python3 client.py | tee "$TMP/client.out"; then
  echo "PASS"
else
  echo "FAIL (see $TMP)"; exit 1
fi
