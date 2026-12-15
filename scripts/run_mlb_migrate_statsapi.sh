#!/usr/bin/env bash
# Run A (ACC-2026-0260, owner go 2026-12-15 18:20Z): move the statsapi feed/live raw that
# baseballr-data/mlb/raw holds (1988-2026) into this repo's mlb/raw/statsapi/{season}/, one season at a time:
#   01 schedule + manifest -> copy captured games (never re-scrape) -> 02 fills only missing finals + hashes
#   -> gate (manifest finals == files, each file parses, gamePk == name) -> commit -> push.
# 2024 is skipped: this repo already holds its own 2024 capture.
# Usage: scripts/run_mlb_migrate_statsapi.sh [first_season] [last_season]   (resumable: re-run skips done seasons)
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/_env.sh"
SRC="${SDV_MLB_MIGRATE_SRC:-C:/Users/saiem/Documents/GitHub-Data/sdv-dev/baseball-dev/baseballr-data/mlb/raw}"
FIRST="${1:-1988}"; LAST="${2:-2026}"
mkdir -p logs; LOG="logs/mlb_migrate_statsapi_$(date +%Y%m%d_%H%M%S).log"
echo "log -> ${LOG}  (watch: tail -f $(pwd)/${LOG})"
exec >>"${LOG}" 2>&1
ts() { date -u +%Y-%m-%dT%H:%M:%SZ; }
echo "$(ts) start seasons ${FIRST}-${LAST} src=${SRC}"
rc=0
for (( y=FIRST; y<=LAST; y++ )); do
  [ "$y" = 2024 ] && { echo "$(ts) ${y}: skip (already captured here)"; continue; }
  if [ -f "mlb/raw/manifest/${y}.csv" ] && git log --oneline -1 --grep="migrate statsapi ${y}" | grep -q .; then
    echo "$(ts) ${y}: done earlier, skip"; continue
  fi
  echo "$(ts) ${y}: schedule"
  "${PY}" python/mlb_raw_01_schedule_scrape.py --season "$y" || { echo "$(ts) ${y}: schedule FAILED"; rc=1; break; }
  mkdir -p "mlb/raw/statsapi/${y}"
  n_src=$(ls "${SRC}/${y}" | wc -l)
  cp -n "${SRC}/${y}"/*.json.gz "mlb/raw/statsapi/${y}/"
  echo "$(ts) ${y}: copied ${n_src} source files"
  # Stage 02 exits 1 when it refuses a game (e.g. a Final game MLB serves with zero plays).
  # Refusals are expected for copies; the reconcile below moves every file the manifest did not
  # capture out of the store, and the gate then requires files == captured games.
  "${PY}" python/mlb_raw_02_statsapi_scrape.py --season "$y" || echo "$(ts) ${y}: stage 02 refused some games (rc=1); reconciling"
  "${PY}" scripts/_reconcile_statsapi.py "$y" "${UPSTREAM_EMPTY:-C:/sdv-cache/lane-g-mlb-not-in-store}" || { echo "$(ts) ${y}: reconcile FAILED"; rc=1; break; }
  "${PY}" - "$y" <<'PY' || { echo "$(ts) ${y}: GATE FAILED"; rc=1; break; }
import csv, gzip, json, sys
from pathlib import Path
y = sys.argv[1]
rows = list(csv.DictReader(open(f"mlb/raw/manifest/{y}.csv", encoding="utf-8")))
files = {p.name.split(".")[0]: p for p in Path(f"mlb/raw/statsapi/{y}").glob("*.json.gz")}
want = {r["game_pk"] for r in rows if r.get("statsapi_path")}
missing = sorted(want - set(files))
bad = []
for pk, p in files.items():
    try:
        if str(json.loads(gzip.decompress(p.read_bytes()))["gamePk"]) != pk:
            bad.append(pk)
    except Exception:
        bad.append(pk)
extra = sorted(set(files) - {r["game_pk"] for r in rows})
print(f"gate {y}: manifest={len(rows)} with_statsapi={len(want)} files={len(files)} missing={len(missing)} bad={len(bad)} extra_not_in_manifest={len(extra)} {extra[:5]}")
sys.exit(1 if (missing or bad or len(files) != len(want)) else 0)
PY
  git add -A -- "mlb/raw/statsapi/${y}" "mlb/raw/manifest/${y}.csv" mlb/raw/manifest/index.csv "mlb/raw/schedule/${y}.json.gz"
  git commit -q -m "data(mlb): migrate statsapi ${y} from baseballr-data" || true
  for i in 1 2 3; do git fetch -q origin && git rebase -q origin/main && git push -q origin HEAD:main && break; sleep 5; done
  echo "$(ts) ${y}: pushed $(git rev-parse --short HEAD)"
done
echo "$(ts) end"
echo "EXIT=${rc}"
