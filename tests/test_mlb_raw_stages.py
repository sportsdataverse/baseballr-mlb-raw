"""MLB raw-capture stage gate — numbering, wiring, and the persist guards.

No network, no repo-tree writes. The guard tests are the runnable check that
the "never persist an empty or error payload" invariant actually holds; the
wiring tests mirror ``test_stage_numbering.py`` for the NCAA stages.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import importlib
import importlib.util
import io
import json
import re
import subprocess
from datetime import date
from pathlib import Path

import pytest
from mlb_raw import core, savant, schedule, statsapi

REPO = Path(__file__).resolve().parents[1]

STAGES = (
    ("01", "mlb_raw_01_schedule_scrape", "mlb_raw.schedule"),
    ("02", "mlb_raw_02_statsapi_scrape", "mlb_raw.statsapi"),
    ("03", "mlb_raw_03_savant_scrape", "mlb_raw.savant"),
)


# ------------------------------------------------------------------- wiring


def test_stage_set_and_ordering() -> None:
    shims = sorted(p.name for p in REPO.glob("python/mlb_raw_[0-9][0-9]_*.py"))
    numbers = [s.split("_")[2] for s in shims]
    assert numbers == sorted(numbers)
    assert set(numbers) == {num for num, _, _ in STAGES}


@pytest.mark.parametrize("num,shim,delegate", STAGES)
def test_shim_delegates(monkeypatch, num, shim, delegate) -> None:
    mod = importlib.import_module(shim)
    seen: "list[list[str]]" = []
    monkeypatch.setattr(
        importlib.import_module(delegate), "main", lambda argv: seen.append(argv) or 7
    )
    assert mod.main(["--season", "2024"]) == 7
    assert seen == [["--season", "2024"]]


@pytest.mark.parametrize("num,shim,delegate", STAGES)
def test_launcher_invokes_its_own_shim(num, shim, delegate) -> None:
    (script,) = sorted(REPO.glob(f"scripts/run_mlb_{num}_*.sh"))
    text = script.read_text(encoding="utf-8")
    assert f"python/{shim}.py" in text
    # Sourced, not run: _env.sh sets PY/PYTHONPATH and defines run_stage in the
    # launcher's own shell. (The OFFLINE=1 prefix this used to assert gated a
    # proxy block that only the NCAA repos need -- it left with the split.)
    assert 'source "$(dirname "$0")/_env.sh"' in text


@pytest.mark.parametrize("num,shim,delegate", STAGES)
def test_delegate_main_parses_argv(num, shim, delegate) -> None:
    mod = importlib.import_module(delegate)
    with pytest.raises(SystemExit) as ei:
        mod.main(["--help"])
    assert ei.value.code == 0


def test_runbook_lists_every_stage() -> None:
    text = (REPO / "RUNBOOK.md").read_text(encoding="utf-8")
    for _, shim, _ in STAGES:
        assert shim in text, shim
    for script in REPO.glob("scripts/run_mlb_[0-9][0-9]_*.sh"):
        assert re.search(rf"\b{re.escape(script.name)}\b", text), script.name


# -------------------------------------------------------------- persist guards


_FINAL = {"gameData": {"status": {"abstractGameState": "Final"}}}


def _good_feed() -> dict:
    play = {
        "about": {"atBatIndex": 0},
        "playEvents": [{"isPitch": True, "details": {"x": "y" * 400}}],
    }
    return {
        "gamePk": 746694,
        **_FINAL,
        "liveData": {
            "plays": {"allPlays": [play] * 60},
            "boxscore": {"teams": {"home": {}, "away": {}}},
        },
    }


@pytest.mark.parametrize(
    "payload,why",
    [
        ({}, "no gamePk"),
        ("not a dict", "not a dict"),
        ({"gamePk": 1, **_FINAL, "liveData": {"plays": {"allPlays": []}}}, "zero plays"),
        ({"messageNumber": 10, "message": "Object not found"}, "error body"),
        (
            {
                "gamePk": 1,
                **_FINAL,
                "liveData": {"plays": {"allPlays": [{"a": 1}]}, "boxscore": {"teams": {}}},
            },
            "no teams",
        ),
        # structurally valid but far too small to be a real completed game
        (
            {
                "gamePk": 1,
                **_FINAL,
                "liveData": {
                    "plays": {"allPlays": [{"a": 1}]},
                    "boxscore": {"teams": {"home": {}}},
                },
            },
            "tiny",
        ),
    ],
)
def test_statsapi_guard_refuses_and_writes_nothing(tmp_path, payload, why) -> None:
    out = tmp_path / "x.json.gz"
    assert core.persist_json(out, payload, statsapi._validate) is None, why
    assert not out.exists(), f"{why}: a rejected payload must leave NO file behind"


def test_statsapi_guard_refuses_a_feed_that_is_not_final() -> None:
    """The schedule said final, the feed was still the pregame body (849817), or had one play in (824785)."""
    fixture = Path(__file__).parent / "fixtures" / "mlb_capture" / "849817_pregame.json.gz"
    pregame = json.loads(gzip.decompress(fixture.read_bytes()))
    assert pregame["gameData"]["status"]["abstractGameState"] == "Preview"
    assert statsapi._validate(pregame) == "not final"

    in_progress = _good_feed()
    in_progress["gameData"] = {"status": {"abstractGameState": "Live"}}
    assert statsapi._validate(in_progress) == "not final"


def test_statsapi_guard_accepts_a_real_shaped_payload(tmp_path) -> None:
    out = tmp_path / "ok.json.gz"
    n = core.persist_json(out, _good_feed(), statsapi._validate)
    assert n and out.exists()
    assert json.loads(gzip.decompress(out.read_bytes()))["gamePk"] == 746694


@pytest.mark.parametrize("text", ["", "game_pk,release_speed", "no_such_column\n1\n"])
def test_savant_guard_refuses_header_only_or_wrong_shape(tmp_path, text) -> None:
    out = tmp_path / "x.csv.gz"
    assert core.persist_text(out, text, savant._validate_slice) is None
    assert not out.exists()


def test_savant_guard_accepts_one_data_row(tmp_path) -> None:
    out = tmp_path / "ok.csv.gz"
    assert core.persist_text(out, "game_pk,release_speed\n746694,95.1\n", savant._validate_slice)
    assert out.exists()


# ------------------------------------------------------------ core invariants


def test_gzip_bytes_are_deterministic(tmp_path) -> None:
    """Re-capturing an unchanged payload must reproduce identical bytes (git no-op)."""
    a, b = tmp_path / "a.json.gz", tmp_path / "b.json.gz"
    core.persist_json(a, _good_feed(), statsapi._validate)
    core.persist_json(b, _good_feed(), statsapi._validate)
    assert a.read_bytes() == b.read_bytes()


def test_manifest_roundtrips_and_dedupes(tmp_path) -> None:
    rows = [
        {
            "game_pk": 2,
            "game_date": "2024-04-02",
            "season": 2024,
            "game_type": "R",
            "status_code": "F",
        },
        {
            "game_pk": 1,
            "game_date": "2024-04-01",
            "season": 2024,
            "game_type": "R",
            "status_code": "F",
        },
    ]
    core.write_manifest(tmp_path, 2024, rows)
    back = core.read_manifest(tmp_path, 2024)
    assert sorted(back) == [1, 2]
    assert back[1]["game_date"] == "2024-04-01"
    idx = core.refresh_index(tmp_path)
    assert "2024" in idx.read_text(encoding="utf-8")


def test_raw_root_precedence(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SDV_MLB_RAW_ROOT", str(tmp_path / "env"))
    assert core.raw_root(str(tmp_path / "arg")) == tmp_path / "arg"  # --root wins
    assert core.raw_root(None) == tmp_path / "env"
    monkeypatch.delenv("SDV_MLB_RAW_ROOT")
    assert core.raw_root(None).as_posix().endswith("mlb/raw")


def test_savant_day_window_is_the_only_uncapped_window() -> None:
    """A one-day Savant window must stay far under the 25,000-row cap.

    Busiest day measured across 2008-2024 is 4,777 rows; a 7-day window returns
    exactly 25,000 (truncated). This locks the constant the stage asserts on.
    """
    assert core.SAVANT_ROW_CAP == 25_000
    assert 4_777 < core.SAVANT_ROW_CAP / 4


# ------------------------------------------------- work-list correctness (PR #17 review)


def test_a_manifest_entry_is_not_proof_of_capture(tmp_path) -> None:
    """A recorded path whose file is gone must be requeued, not treated as done.

    The per-item skip is presence-based (``already_captured``); the work list
    must use the same authority or a deleted/truncated file is skipped forever.
    """
    row = {"game_pk": 1, "statsapi_path": "statsapi/2024/1.json.gz"}
    p = core.statsapi_path(tmp_path, 2024, 1)
    assert core.outstanding(tmp_path, row, "statsapi", p), "missing file must requeue"

    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"x" * 5_000)
    assert not core.outstanding(tmp_path, row, "statsapi", p)

    p.write_bytes(b"x")  # truncated below the min-bytes floor
    assert core.outstanding(tmp_path, row, "statsapi", p), "truncated file must requeue"

    assert core.outstanding(tmp_path, {"game_pk": 1}, "statsapi", p), (
        "no path recorded -> outstanding"
    )


def test_limit_zero_means_zero_and_negative_is_rejected() -> None:
    """``if limit:`` silently treats 0 as 'no limit' -- a chunked run's worst footgun."""
    items = [1, 2, 3]
    assert core.head(items, None) == items
    assert core.head(items, 0) == []
    assert core.head(items, 2) == [1, 2]
    with pytest.raises(ValueError):
        core.head(items, -1)
    assert core.nonneg_int("3") == 3
    with pytest.raises(Exception):
        core.nonneg_int("-1")


def test_settled_counts_whole_days_back_from_today() -> None:
    today = date(2027, 4, 13)
    assert core.settled({"game_date": "2027-04-06"}, 7, today)
    assert not core.settled({"game_date": "2027-04-07"}, 7, today)
    assert core.settled({"game_date": "2027-04-13"}, 0, today)
    assert not core.settled({"game_date": ""}, 7, today)


# ---------------------------------------------------------------- stage 03 runs

SAVANT_DAY = (
    Path(__file__).parent / "fixtures" / "mlb_capture" / "savant_2024-07-04.csv"
).read_text(encoding="utf-8")


def _season(root, games) -> None:
    core.write_manifest(
        root,
        2024,
        [
            {"game_pk": pk, "game_date": day, "season": 2024, "game_type": "R", "status_code": "F"}
            for pk, day in games
        ],
    )


def _serve(monkeypatch, answers) -> "list[str]":
    """``_get`` answering per day; an exception is raised, a missing day fails the test."""
    asked: "list[str]" = []

    def get(url, params):
        asked.append(params["game_date_gt"])
        a = answers[params["game_date_gt"]]
        if isinstance(a, Exception):
            raise a
        return a

    monkeypatch.setattr("sportsdataverse.mlb.mlb_statcast_runtime._get", get)
    monkeypatch.setenv("SDV_MLB_RAW_SAVANT_SLEEP", "0")
    monkeypatch.setenv("SDV_MLB_RAW_SAVANT_FAIL_SLEEP", "0")
    return asked


def test_savant_failed_day_is_reported_and_asked_again(tmp_path, monkeypatch, capsys) -> None:
    """An HTML page with a 200 used to read as a day without pitches: exit 0, games missing."""
    _season(tmp_path, [(744834, "2024-07-04"), (744912, "2024-07-04"), (1, "2024-07-05")])
    _serve(monkeypatch, {"2024-07-04": SAVANT_DAY, "2024-07-05": "<html>Access Denied</html>"})
    assert savant.main(["--season", "2024", "--root", str(tmp_path)]) == 1
    assert "failed_days=['2024-07-05']" in capsys.readouterr().out
    got = core.read_manifest(tmp_path, 2024)
    assert [got[p]["savant_rows"] for p in (744834, 744912, 1)] == ["40", "40", ""]

    asked = _serve(monkeypatch, {"2024-07-05": ConnectionError("reset")})
    assert savant.main(["--season", "2024", "--root", str(tmp_path)]) == 1
    assert asked == ["2024-07-05"], "only the failed day is asked again"


def test_savant_stops_after_three_failed_days_in_a_row(tmp_path, monkeypatch) -> None:
    days = [f"2024-07-0{d}" for d in range(1, 7)]
    _season(tmp_path, list(enumerate(days, 1)))
    asked = _serve(monkeypatch, {d: ConnectionError("refused") for d in days})
    assert savant.main(["--season", "2024", "--root", str(tmp_path)]) == 1
    assert asked == days[: savant.MAX_CONSECUTIVE_FAILURES]


def test_savant_names_a_game_with_no_rows(tmp_path, monkeypatch, capsys) -> None:
    _season(tmp_path, [(744834, "2024-07-04"), (744912, "2024-07-04"), (999, "2024-07-04")])
    _serve(monkeypatch, {"2024-07-04": SAVANT_DAY})
    assert savant.main(["--season", "2024", "--root", str(tmp_path)]) == 0
    assert "no rows on their day for [999]" in capsys.readouterr().out


def _git(cwd, *args) -> str:
    who = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
    return subprocess.run(
        ["git", *who, *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


def test_savant_commits_the_last_days_and_pushes_over_a_newer_remote(tmp_path, monkeypatch) -> None:
    """A run used to leave the days after its last full batch uncommitted."""
    for k in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{k}_NAME", "t")
        monkeypatch.setenv(f"GIT_{k}_EMAIL", "t@example.com")
    monkeypatch.setattr(core.time, "sleep", lambda s: None)
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", "remote")
    _git(tmp_path, "clone", "-q", "remote", "a")
    root = tmp_path / "a" / "mlb" / "raw"
    _season(root, [(744834, "2024-07-04"), (744912, "2024-07-04")])
    _git(tmp_path / "a", "checkout", "-q", "-B", "main")
    _git(tmp_path / "a", "add", "mlb")
    _git(tmp_path / "a", "commit", "-q", "-m", "manifest")
    _git(tmp_path / "a", "push", "-q", "origin", "main")
    _git(tmp_path, "clone", "-q", "remote", "b")
    (tmp_path / "b" / "other.txt").write_text("x")
    _git(tmp_path / "b", "add", "other.txt")
    _git(tmp_path / "b", "commit", "-q", "-m", "someone else")
    _git(tmp_path / "b", "push", "-q", "origin", "main")

    _serve(monkeypatch, {"2024-07-04": SAVANT_DAY})
    args = ["--season", "2024", "--root", str(root), "--commit-every", "30", "--push"]
    assert savant.main(args) == 0
    files = _git(tmp_path / "remote", "ls-tree", "-r", "--name-only", "main").split()
    assert "other.txt" in files
    assert "mlb/raw/savant/2024/744834.csv.gz" in files


# ---------------------------------------------------------------- in-season runs


def _stored_feed() -> dict:
    """A feed that is still big enough once gzipped to count as captured on the next run."""
    pad = "".join(hashlib.sha256(bytes([i % 256, i // 256])).hexdigest() for i in range(400))
    return {**_good_feed(), "pad": pad}


def _feeds(monkeypatch, answers) -> "list[int]":
    """``mlb_pbp_live`` answering per game; an exception is raised."""
    asked: "list[int]" = []

    def live(game_pk, **kwargs):
        asked.append(game_pk)
        a = answers[game_pk]
        if isinstance(a, Exception):
            raise a
        return a

    monkeypatch.setattr("sportsdataverse.mlb.mlb_api_extra.mlb_pbp_live", live)
    monkeypatch.setenv("SDV_MLB_RAW_STATSAPI_SLEEP", "0")
    return asked


def test_statsapi_failed_game_is_reported_and_asked_again(tmp_path, monkeypatch, capsys) -> None:
    """``{}`` is what the client answers for a 403; an exception used to lose the whole run."""
    _season(tmp_path, [(1, "2024-07-04"), (2, "2024-07-05"), (3, "2024-07-06")])
    _feeds(monkeypatch, {1: _stored_feed(), 2: {}, 3: ConnectionError("reset")})
    assert statsapi.main(["--season", "2024", "--root", str(tmp_path)]) == 1
    assert "captured=1 refused=0 failed=[2, 3]" in capsys.readouterr().out
    got = core.read_manifest(tmp_path, 2024)
    assert [bool(got[p]["statsapi_path"]) for p in (1, 2, 3)] == [True, False, False]

    asked = _feeds(monkeypatch, {2: _stored_feed(), 3: _stored_feed()})
    assert statsapi.main(["--season", "2024", "--root", str(tmp_path)]) == 0
    assert asked == [2, 3], "only the failed games are asked again"


def test_statsapi_stops_after_three_failed_games_in_a_row(tmp_path, monkeypatch) -> None:
    _season(tmp_path, [(pk, "2024-07-04") for pk in range(1, 7)])
    asked = _feeds(monkeypatch, {pk: {} for pk in range(1, 7)})
    assert statsapi.main(["--season", "2024", "--root", str(tmp_path)]) == 1
    assert asked == [1, 2, 3]


def test_both_stages_leave_out_games_that_are_not_settled(tmp_path, monkeypatch) -> None:
    _season(tmp_path, [(744834, "2024-07-04"), (744912, "2024-07-04"), (3, "2024-07-05")])

    class Clock(core.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2024, 7, 11, 12, tzinfo=tz)

    monkeypatch.setattr(core, "datetime", Clock)
    args = ["--season", "2024", "--root", str(tmp_path), "--min-age-days", "7"]
    games = _feeds(monkeypatch, {744834: _stored_feed(), 744912: _stored_feed()})
    days = _serve(monkeypatch, {"2024-07-04": SAVANT_DAY})
    assert statsapi.main(args) == 0 and savant.main(args) == 0
    assert games == [744834, 744912]
    assert days == ["2024-07-04"]


def test_schedule_and_statsapi_commit_and_push(tmp_path, monkeypatch) -> None:
    for k in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{k}_NAME", "t")
        monkeypatch.setenv(f"GIT_{k}_EMAIL", "t@example.com")
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", "remote")
    _git(tmp_path, "clone", "-q", "remote", "a")
    _git(tmp_path / "a", "checkout", "-q", "-B", "main")
    root = tmp_path / "a" / "mlb" / "raw"
    feed = _stored_feed()
    game = {"gamePk": 746694, "gameType": "R", "officialDate": "2024-07-06"}
    game["status"] = {"codedGameState": "F"}
    monkeypatch.setattr(
        "sportsdataverse.mlb.mlb_api_extra.mlb_schedule", lambda **k: {"dates": [{"games": [game]}]}
    )
    _feeds(monkeypatch, {746694: feed})
    base = ["--season", "2024", "--root", str(root)]
    assert schedule.main([*base, "--force", "--commit", "--push"]) == 0
    assert statsapi.main([*base, "--commit-every", "200", "--push"]) == 0
    files = _git(tmp_path / "remote", "ls-tree", "-r", "--name-only", "main").split()
    assert "mlb/raw/schedule/2024.json.gz" in files
    assert "mlb/raw/statsapi/2024/746694.json.gz" in files

    # a second run finds nothing new and makes no commit
    before = _git(tmp_path / "remote", "rev-parse", "main")
    assert schedule.main([*base, "--force", "--commit", "--push"]) == 0
    assert statsapi.main([*base, "--commit-every", "200", "--push"]) == 0
    assert _git(tmp_path / "remote", "rev-parse", "main") == before


# ---------------------------------------------------------------- compare_capture.py


def _compare_module():
    spec = importlib.util.spec_from_file_location(
        "compare_capture", REPO / "scripts" / "compare_capture.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_compare_tells_a_new_row_order_from_a_changed_value(tmp_path) -> None:
    head, *rows = SAVANT_DAY.strip().split("\n")
    pk = head.split(",").index("game_pk")
    one = [r for r in csv.reader(rows) if r[pk] == "744834"]
    speed = head.split(",").index("release_speed")

    def write(root, game_pk, games) -> None:
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerows([head.split(","), *games])
        core.persist_text(core.savant_path(root, 2024, game_pk), buf.getvalue(), lambda t: None)

    revised = [list(r) for r in one]
    revised[0][speed] = "1.0"
    for game_pk, fresh in ((1, one), (2, one[::-1]), (3, revised), (4, one[1:])):
        write(tmp_path / "stored", game_pk, one)
        write(tmp_path / "fresh", game_pk, fresh)
    write(tmp_path / "fresh", 5, one)
    for name, status in (("stored", "Final"), ("fresh", "Game Over")):
        feed = {"gamePk": 1, "players": {"ID7": {"age": 30}}, "plays": [{"d": status}] * 2}
        core.persist_json(core.statsapi_path(tmp_path / name, 2024, 1), feed, lambda o: None)

    got = _compare_module().compare(2024, tmp_path / "fresh", tmp_path / "stored")
    assert got["savant"]["games"] == {
        "identical": 1,
        "only_reordered": 1,
        "values_changed": 2,
        "not_stored": 1,
    }
    assert got["savant"]["changes"] == {"release_speed": 1, "<row only stored>": 1}
    assert got["statsapi"] == {"games": {"values_changed": 1}, "changes": {".plays[].d": 2}}
