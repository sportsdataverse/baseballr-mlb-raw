"""Stage 02 -- one statsapi ``feed/live`` payload per game.

``GET /api/v1.1/game/{gamePk}/feed/live`` is the whole game in one request.
Measured containment (2024-07-06, gamePk 746694): ``/game/{pk}/playByPlay``
minus its ``copyright`` key is **byte-identical** to ``liveData.plays``, and
``/game/{pk}/linescore`` to ``liveData.linescore``; ``/game/{pk}/boxscore``
matches except under ``teams`` (the standalone endpoint re-hydrates season
stats as-of fetch time, so it is not reproducible -- another reason
``feed/live`` is the canonical capture). So one request per game replaces
four, and nothing is lost.

The payload is stored whole. No allowlist: ``liveData.plays.allPlays[].playEvents``
is 69% of the compressed bytes, and it is the only source of non-pitch events
(substitutions, pickoffs, mound visits, replay reviews) and of statsapi's own
pitch-call vocabulary -- Savant carries neither.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional

from mlb_raw import core


class FeedFetchError(RuntimeError):
    """A game whose feed could not be fetched: nothing is known about it, so it stays outstanding."""


def _validate(payload: object) -> Optional[str]:
    """Reject anything that is not a completed game's real feed."""
    if not isinstance(payload, dict):
        return "not a dict"
    if not payload.get("gamePk"):
        return "no gamePk"
    # The schedule can say final while feed/live still serves the pregame or in-progress body. Saving
    # that would freeze it: the file is on disk, so no later run asks again.
    if ((payload.get("gameData") or {}).get("status") or {}).get("abstractGameState") != "Final":
        return "not final"
    live = payload.get("liveData") or {}
    plays = (live.get("plays") or {}).get("allPlays") or []
    if not plays:
        return "zero plays"
    if not (live.get("boxscore") or {}).get("teams"):
        return "no boxscore teams"
    if len(core.canonical_json(payload)) < core.MIN_STATSAPI_BYTES:
        return "payload below the minimum-real-game size"
    return None


def capture_game(root: Path, season: int, game_pk: int, *, force: bool = False) -> "Optional[dict]":
    """Fetch + persist one game. Returns the manifest fragment, or ``None`` on a refusal."""
    from sportsdataverse.mlb.mlb_api_extra import mlb_pbp_live

    out = core.statsapi_path(root, season, game_pk)
    if not force and core.already_captured(out, min_bytes=core.MIN_STATSAPI_BYTES // 4):
        # Re-hash on the resume path too: the manifest doubles as the integrity
        # index, so a resumed run must not leave a captured game with a blank sha.
        return {
            "statsapi_path": core.rel(root, out),
            "statsapi_bytes": out.stat().st_size,
            "statsapi_sha256": core.sha256_of(out),
        }
    try:
        payload = mlb_pbp_live(game_pk)
    except Exception as e:  # any transport or status error: same answer, ask again next run
        raise FeedFetchError(f"{type(e).__name__}: {e}") from e
    core.pace("SDV_MLB_RAW_STATSAPI_SLEEP", 0.15)
    if not isinstance(payload, dict) or not payload.get("gamePk"):
        # mlb_pbp_live answers {} for a 403, a 5xx or a body that is not JSON
        raise FeedFetchError(f"no game in the answer: {str(payload)[:120]!r}")
    n = core.persist_json(out, payload, _validate)
    if n is None:
        return None
    return {
        "statsapi_path": core.rel(root, out),
        "statsapi_bytes": n,
        "statsapi_sha256": core.sha256_of(out),
    }


def run(
    season: int,
    root: Path,
    *,
    game_types: "tuple[str, ...]" = core.DEFAULT_GAME_TYPES,
    limit: Optional[int] = None,
    min_age_days: int = 0,
    force: bool = False,
    commit_every: int = 0,
    push: bool = False,
) -> int:
    """Capture ``season``; returns the refused games plus the ones that failed."""
    manifest = core.read_manifest(root, season)
    if not manifest:
        raise SystemExit(f"no manifest for {season} -- run stage 01 first")
    todo = [
        r
        for r in manifest.values()
        if r["game_type"] in game_types
        and r["status_code"] == "F"
        and core.settled(r, min_age_days)
        and (
            force
            or core.outstanding(
                root, r, "statsapi", core.statsapi_path(root, season, int(r["game_pk"]))
            )
        )
    ]
    todo.sort(key=lambda r: (r["game_date"], int(r["game_pk"])))
    todo = core.head(todo, limit)
    print(
        f"statsapi {season}: {len(todo)} games to capture (of {len(manifest)} in manifest)",
        flush=True,
    )

    def save(through: str) -> None:
        core.write_manifest(root, season, manifest.values())
        core.refresh_index(root)
        if not commit_every:
            return
        committed = core.git_commit(
            root,
            [
                root / "statsapi" / str(season),
                core.manifest_path(root, season),
                core.index_path(root),
            ],
            f"data(mlb-raw): statsapi feed/live {season} (through {through})",
        )
        if committed and push:
            core.git_push(root)

    done = refused = in_a_row = 0
    last = ""
    failed: "list[int]" = []
    for i, r in enumerate(todo, 1):
        pk = int(r["game_pk"])
        try:
            frag = capture_game(root, season, pk, force=force)
        except FeedFetchError as e:
            failed.append(pk)
            in_a_row += 1
            print(f"  [{i}/{len(todo)}] {pk} {r['game_date']}: FAILED {e}", flush=True)
            if in_a_row >= core.MAX_CONSECUTIVE_FAILURES:
                print(f"statsapi {season}: {in_a_row} failed games in a row, stopping", flush=True)
                break
            continue
        in_a_row = 0
        last = r["game_date"]
        if frag is None:
            refused += 1
            print(
                f"  [{i}/{len(todo)}] {pk} {r['game_date']}: REFUSED (empty/invalid payload, nothing written)",
                flush=True,
            )
        else:
            manifest[pk].update(frag)
            done += 1
            if i % 25 == 0 or i == len(todo):
                print(
                    f"  [{i}/{len(todo)}] {pk} {r['game_date']} ok={done} refused={refused}",
                    flush=True,
                )
        if commit_every and i % commit_every == 0:
            save(last)
    if last:
        save(last)
    print(f"statsapi {season}: captured={done} refused={refused} failed={failed}", flush=True)
    return refused + len(failed)


def main(argv: "Optional[list[str]]" = None) -> int:
    ap = argparse.ArgumentParser(description="Stage 02 -- MLB statsapi feed/live per-game capture")
    ap.add_argument("--season", type=int, required=True)
    ap.add_argument("--root", default=None)
    ap.add_argument(
        "--game-types",
        default=",".join(core.DEFAULT_GAME_TYPES),
        help="comma-separated statsapi gameType codes (default R,F,D,L,W -- regular + postseason)",
    )
    ap.add_argument(
        "--limit", type=core.nonneg_int, default=None, help="stop after N games (chunked runs)"
    )
    ap.add_argument(
        "--min-age-days",
        type=core.nonneg_int,
        default=0,
        help="leave out games played less than N days ago (default 0 = every final game)",
    )
    ap.add_argument("--force", action="store_true", help="re-fetch games already on disk")
    ap.add_argument(
        "--commit-every",
        type=core.nonneg_int,
        default=0,
        help="git-commit every N games and at the end (0 = never commit)",
    )
    ap.add_argument("--push", action="store_true", help="push after each commit")
    a = ap.parse_args(argv)
    if a.push and not a.commit_every:
        ap.error("--push needs --commit-every")
    root = core.raw_root(a.root)
    problems = run(
        a.season,
        root,
        game_types=tuple(t.strip() for t in a.game_types.split(",") if t.strip()),
        limit=a.limit,
        min_age_days=a.min_age_days,
        force=a.force,
        commit_every=a.commit_every,
        push=a.push,
    )
    return 1 if problems else 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
