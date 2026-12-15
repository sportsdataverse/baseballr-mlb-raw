"""Keep only manifest-captured games in mlb/raw/statsapi/{season} (Run A, ACC-2026-0260).

baseballr-data's copy also holds payloads stage 02 never accepts: Final games MLB serves with
zero plays (refused), and cancelled games (status C) the manifest lists but never captures.
The per-season manifest is the source of truth for what exists, so every file whose game_pk
has no statsapi_path row moves out of the store to KEEP/{season}/ (zero_play/ or not_captured/),
preserved, and is listed here. Prints one line per season; exit 0.
Usage: python scripts/_reconcile_statsapi.py SEASON KEEP_DIR
"""
import csv, gzip, json, shutil, sys
from pathlib import Path

y, keep = sys.argv[1], Path(sys.argv[2]) / sys.argv[1]
have = {
    r["game_pk"]
    for r in csv.DictReader(open(f"mlb/raw/manifest/{y}.csv", encoding="utf-8"))
    if r.get("statsapi_path")
}
moved = {"zero_play": [], "not_captured": []}
for p in sorted(Path(f"mlb/raw/statsapi/{y}").glob("*.json.gz")):
    pk = p.name.split(".")[0]
    if pk in have:
        continue
    d = json.loads(gzip.decompress(p.read_bytes()))
    kind = "not_captured" if (d.get("liveData") or {}).get("plays", {}).get("allPlays") else "zero_play"
    (keep / kind).mkdir(parents=True, exist_ok=True)
    shutil.move(str(p), keep / kind / p.name)
    moved[kind].append(pk)
print(
    f"reconcile {y}: moved zero_play={len(moved['zero_play'])} not_captured(with plays)={len(moved['not_captured'])}"
    f" -> {keep}; not_captured: {' '.join(moved['not_captured'][:20])}"
)
