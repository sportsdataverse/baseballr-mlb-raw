"""Compare a scratch capture with the stored files, game by game, and say what differs.

A sha256 only says that two captures are not the same bytes. This tells a new row order from a
changed value: Savant rows are matched on (at_bat_number, pitch_number), and a Stats API feed is
walked key by key. Prints a count per surface, then the columns or paths that changed.
Usage: python scripts/compare_capture.py SEASON SCRATCH_ROOT [STORED_ROOT]
"""

from __future__ import annotations

import csv
import io
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Iterator

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
from mlb_raw import core  # noqa: E402

KEY = ("at_bat_number", "pitch_number")


def savant_changes(old: str, new: str) -> Counter:
    """Changed cells per column, plus rows that only one side has. Empty = same rows."""

    def rows(text: str) -> "dict[tuple, dict]":
        got = list(csv.DictReader(io.StringIO(text)))
        by_key = {tuple(r[k] for k in KEY): r for r in got}
        if len(by_key) != len(got):
            raise ValueError(f"{KEY} does not identify a row")
        return by_key

    a, b = rows(old), rows(new)
    out: Counter = Counter()
    for k in a.keys() ^ b.keys():
        out["<row only stored>" if k in a else "<row only fresh>"] += 1
    for k in a.keys() & b.keys():
        out.update(c for c in {**a[k], **b[k]} if a[k].get(c) != b[k].get(c))
    return out


def feed_changes(old: object, new: object, path: str = "") -> "Iterator[str]":
    """Paths whose value differs, with list positions and player ids folded together."""
    if isinstance(old, dict) and isinstance(new, dict):
        for k in old.keys() | new.keys():
            sub = f"{path}.{re.sub(r'^ID[0-9]+$', 'ID*', k)}"
            if k in old and k in new:
                yield from feed_changes(old[k], new[k], sub)
            else:
                yield sub + (" (only stored)" if k in old else " (only fresh)")
    elif isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
        for x, y in zip(old, new):
            yield from feed_changes(x, y, path + "[]")
    elif old != new:
        yield path


def compare(season: int, scratch: Path, stored: Path) -> "dict[str, dict]":
    report = {}
    for surface, path_of in (("statsapi", core.statsapi_path), ("savant", core.savant_path)):
        n: Counter = Counter()
        changes: Counter = Counter()
        for fresh in sorted((scratch / surface / str(season)).glob("*.gz")):
            held = path_of(stored, season, int(fresh.name.split(".")[0]))
            if not held.is_file():
                n["not_stored"] += 1
                continue
            if fresh.read_bytes() == held.read_bytes():
                n["identical"] += 1
                continue
            old, new = core.read_gz_text(held), core.read_gz_text(fresh)
            if surface == "savant":
                diff = savant_changes(old, new)
            else:
                diff = Counter(feed_changes(json.loads(old), json.loads(new)))
            n["values_changed" if diff else "only_reordered"] += 1
            changes.update(diff)
        report[surface] = {"games": dict(n), "changes": changes}
    return report


def main(argv: "list[str]") -> int:
    season, scratch = int(argv[0]), Path(argv[1])
    stored = Path(argv[2]) if len(argv) > 2 else Path("mlb/raw")
    for surface, r in compare(season, scratch, stored).items():
        print(f"{surface} {season}: {r['games']}")
        for what, count in r["changes"].most_common(25):
            print(f"    {count:>6}  {what}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main(sys.argv[1:]))
