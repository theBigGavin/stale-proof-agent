#!/usr/bin/env bash
# End-to-end demo of staleproof: fresh -> stale, with exit codes printed.
# Safe to run anywhere; all files go to a temp dir.
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
HB="$(mktemp -d)/heartbeats.log"
trap 'rm -f "$HB"' EXIT

echo "== 1. two pipelines finish successfully, each records a heartbeat =="
python3 "$HERE/staleproof.py" mark --pipeline nightly-build --file "$HB"
python3 "$HERE/staleproof.py" mark --pipeline data-sync     --file "$HB"

echo
echo "== 2. checker run while everything is fresh (expect exit 0) =="
python3 "$HERE/staleproof.py" check \
    --pipeline nightly-build --pipeline data-sync \
    --max-age-minutes 60 --file "$HB"
echo "check exit=$?"

echo
echo "== 3. nightly-build dies silently: back-date its last heartbeat =="
python3 - "$HB" <<'PY'
import datetime, json, sys
path = sys.argv[1]
old = (datetime.datetime.now(datetime.timezone.utc)
       - datetime.timedelta(hours=30)).strftime('%Y-%m-%dT%H:%M:%SZ')
lines = [json.loads(l) for l in open(path, encoding='utf-8')]
for r in lines:
    if r['pipeline'] == 'nightly-build':
        r['ts'] = old
with open(path, 'w', encoding='utf-8') as fh:
    for r in lines:
        fh.write(json.dumps(r) + '\n')
print('nightly-build last success back-dated to', old)
PY

echo
echo "== 4. same checker run now fails (expect exit 1, names the dead one) =="
python3 "$HERE/staleproof.py" check \
    --pipeline nightly-build --pipeline data-sync \
    --max-age-minutes 60 --file "$HB"
echo "check exit=$?"
