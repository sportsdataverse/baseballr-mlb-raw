# baseballr-mlb-raw

Raw MLB capture for the SportsDataverse baseball stack. Two per-game surfaces —
the **MLB Stats API** `feed/live` payload and the **Baseball Savant** per-game
Statcast export — committed as gzipped files, one per game, plus a per-season
schedule and manifest.

This repo is **scraping-only**. It fetches, validates, and commits payloads. It
does no reshaping, no modeling, and publishes no release assets — that is
[`baseballr-data`](https://github.com/sportsdataverse/baseballr-data)'s job.

## Where this sits

```mermaid
graph LR
  statsapi["statsapi.mlb.com<br/>feed/live"] --> raw
  savant["baseballsavant.mlb.com<br/>statcast_search"] --> raw
  raw["baseballr-mlb-raw<br/><i>(this repo)</i>"] --> data["baseballr-data"]
  data --> rel["sportsdataverse-data<br/>release assets"]
```

```mermaid
flowchart TB
  subgraph this["baseballr-mlb-raw (capture)"]
    s1["python/mlb_raw_01_schedule_scrape.py<br/>-> mlb/raw/schedule/{season}.json.gz"]
    s2["python/mlb_raw_02_statsapi_scrape.py<br/>-> mlb/raw/statsapi/{season}/{game_pk}.json.gz"]
    s3["python/mlb_raw_03_savant_scrape.py<br/>-> mlb/raw/savant/{season}/{game_pk}.csv.gz"]
    s1 --> s2 --> s3
    s1 --> man["mlb/raw/manifest/{season}.csv + index.csv"]
  end
  subgraph sib["baseballr-data (reshape + publish)"]
    r1["python/mlb_model_01_game_state.py"]
    r2["python/mlb_model_02_hitting.py"]
    r3["python/mlb_model_03_pitching.py"]
    r4["python/mlb_model_04_fielding.py"]
  end
  s2 --> r1
  s3 --> r1
  r1 --> r2 & r3 & r4
```

Stage 01 must run before 02/03: the schedule is what enumerates `game_pk`s, and
the manifest it writes is the work list both capture stages filter.

## Reading it without cloning

The tree is ~8.8 GB, so a consumer should read per-game files over HTTP rather
than clone.

**`mlb/raw/manifest/{season}.csv` is the source of truth for what exists** — one
row per scheduled game, with `statsapi_path` / `savant_path` filled in only for
games that were actually captured, alongside `*_bytes` and a `*_sha256` per file
so a consumer can verify what it downloaded. Fetch only the rows that carry a
path.

**Do not derive URLs from the schedule.** The schedule lists every scheduled
game — 2,959 in 2024 — while 2,472 were captured; spring training, exhibitions
and non-final games are deliberately out of scope, so building a URL per
scheduled game produces ~487 requests that 404 by design.

```
mlb/raw/manifest/index.csv          one row per season -- read this first, to discover seasons
mlb/raw/manifest/{season}.csv       one row per game   -- the per-game contract, paths + sha256
mlb/raw/schedule/{season}.json.gz   the raw schedule feed, for reference
```

Paths in the manifest are relative to `mlb/raw/`, so a full URL is the raw base
plus the path:

```
https://raw.githubusercontent.com/sportsdataverse/baseballr-mlb-raw/main/mlb/raw/<statsapi_path>
https://raw.githubusercontent.com/sportsdataverse/baseballr-mlb-raw/main/mlb/raw/<savant_path>
```

e.g. `statsapi/2024/745444.json.gz` and `savant/2024/745444.csv.gz`.

## Coverage

| season | scheduled | completed | captured (statsapi) | captured (savant) | statsapi bytes | savant bytes |
|---|---:|---:|---:|---:|---:|---:|
| 1988 | 2,117 | 2,116 | 2,116 | - | 96,897,571 | - |
| 1989 | 2,121 | 2,120 | 2,120 | - | 97,551,552 | - |
| 1990 | 2,120 | 2,119 | 2,119 | - | 98,618,979 | - |
| 1991 | 2,124 | 2,123 | 2,123 | - | 97,917,148 | - |
| 1992 | 2,126 | 2,125 | 2,125 | - | 94,462,586 | - |
| 1993 | 2,288 | 2,287 | 2,287 | - | 101,061,967 | - |
| 1994 | 1,601 | 1,600 | 1,600 | - | 66,892,502 | - |
| 1995 | 2,049 | 2,048 | 2,048 | - | 87,538,615 | - |
| 1996 | 2,300 | 2,299 | 2,299 | - | 95,962,784 | - |
| 1997 | 2,301 | 2,300 | 2,300 | - | 91,003,257 | - |
| 1998 | 2,463 | 2,462 | 2,462 | - | 93,237,361 | - |
| 1999 | 2,461 | 2,459 | 2,459 | - | 83,314,434 | - |
| 2000 | 2,502 | 2,495 | 2,460 | - | 82,589,110 | - |
| 2001 | 2,585 | 2,464 | 2,464 | - | 82,754,033 | - |
| 2002 | 2,479 | 2,460 | 2,460 | - | 82,871,081 | - |
| 2003 | 2,488 | 2,468 | 2,468 | - | 85,296,079 | - |
| 2004 | 2,482 | 2,462 | 2,462 | - | 87,667,296 | - |
| 2005 | 2,462 | 2,461 | 2,461 | - | 99,361,002 | - |
| 2006 | 2,970 | 2,459 | 2,459 | - | 111,755,934 | - |
| 2007 | 2,956 | 2,459 | 2,459 | - | 138,877,021 | - |
| 2008 | 2,959 | 2,460 | 2,460 | 2,460 | 174,518,882 | 95,161,282 |
| 2009 | 3,034 | 2,460 | 2,460 | 2,460 | 182,904,978 | 97,949,326 |
| 2010 | 2,965 | 2,462 | 2,462 | 2,462 | 194,408,192 | 97,783,482 |
| 2011 | 2,985 | 2,467 | 2,467 | 2,467 | 194,680,371 | 97,672,406 |
| 2012 | 2,981 | 2,467 | 2,467 | 2,467 | 194,066,693 | 97,184,276 |
| 2013 | 3,020 | 2,469 | 2,469 | 2,469 | 194,144,186 | 97,651,977 |
| 2014 | 2,949 | 2,462 | 2,462 | 2,462 | 193,814,325 | 96,798,077 |
| 2015 | 2,969 | 2,465 | 2,465 | 2,465 | 215,260,825 | 105,157,259 |
| 2016 | 2,967 | 2,463 | 2,463 | 2,463 | 217,736,721 | 108,897,479 |
| 2017 | 3,020 | 2,468 | 2,468 | 2,468 | 312,688,490 | 128,326,845 |
| 2018 | 2,969 | 2,464 | 2,464 | 2,464 | 314,591,912 | 127,690,864 |
| 2019 | 2,965 | 2,466 | 2,466 | 2,466 | 316,786,024 | 129,122,654 |
| 2020 | 1,300 | 951 | 951 | 951 | 123,896,455 | 49,848,239 |
| 2021 | 2,885 | 2,466 | 2,466 | 2,466 | 322,182,299 | 128,789,959 |
| 2022 | 2,752 | 2,470 | 2,470 | 2,470 | 320,894,966 | 128,463,636 |
| 2023 | 2,963 | 2,471 | 2,471 | 2,471 | 324,633,635 | 138,053,140 |
| 2024 | 2,959 | 2,472 | 2,472 | 2,472 | 325,457,984 | 147,877,879 |
| 2025 | 2,961 | 2,477 | 2,477 | 2,477 | 326,136,556 | 149,395,568 |
| 2026 | 2,960 | 2,469 | 2,469 | 2,469 | 322,348,485 | 144,079,809 |
| **total** | **101,558** | **91,135** | **91,100** | **45,349** | **6,646,782,291** | **2,165,904,157** |

As of 2026-12-22. Scheduled counts every game on the schedule feed, which in most seasons
includes spring training (`S`) and exhibitions (`E`, `A`). Completed counts the final
regular-season and postseason games (`R`, `D`, `L`, `W`, `F`), which is what the stages filter
to. Every completed game since 2008 has both files.

* Savant's pitch data starts in 2008, so earlier seasons have no Savant file.
* 35 games from 2000 have an empty feed at the source, so they are not captured.
* On 323 of the games since 2008 (the five shortest and 12 others in each season), Savant had
  the same number of pitches as the Stats API feed in 286 and never fewer. Most of the extra
  rows are the four `automatic_ball` rows of an intentional walk.

## Running a capture

See [`RUNBOOK.md`](RUNBOOK.md) for the full operator guide. The short form:

```sh
bash scripts/run_mlb_01_schedule_scrape.sh --season 2024
bash scripts/run_mlb_02_statsapi_scrape.sh --season 2024
bash scripts/run_mlb_03_savant_scrape.sh   --season 2024
```

On GitHub, `season_capture.yml` runs all three every week for the 2027 season, and
`savant_backfill.yml` runs stage 03 for past ones when it is started by hand.

Every stage is **resumable and idempotent**. Resume is presence-based: a game is
outstanding when its file is missing or too small on disk, so an interrupted run
is restarted by re-running the same command — there is no checkpoint file to
corrupt and no flag to remember. Re-capturing an unchanged payload rewrites it to
byte-identical content (gzip is stamped with `mtime=0` and an empty filename
field), so a redundant run is a git no-op rather than a churn commit.

`--limit N` caps a run at N games; `--root` (or `$SDV_MLB_RAW_ROOT`) points the
same code at a different capture tree.

## Design notes

[`docs/mlb-raw-layer.md`](docs/mlb-raw-layer.md) covers the capture contract in
full: the validators and why each floor is set where it is, the manifest schema,
the Savant 25,000-row cap and the headroom measurement behind it, and the
reshape contract `baseballr-data` reads.

## Automation & status

No scheduled workflow yet — captures are operator-run from `RUNBOOK.md` while the
backfill is in progress. CI runs the offline test gate on every push and PR:

[![tests](https://github.com/sportsdataverse/baseballr-mlb-raw/actions/workflows/tests.yml/badge.svg)](https://github.com/sportsdataverse/baseballr-mlb-raw/actions/workflows/tests.yml)

| workflow | trigger | what it gates |
|---|---|---|
| `tests.yml` | push to `main`, PR, manual | pytest (offline), ruff, `bash -n` over `scripts/` |

This repo publishes **no release assets**; its output is the committed tree.

## License

The data in this repository and its releases is licensed under the [Creative Commons Attribution 4.0 International license (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/); see [LICENSE](LICENSE). You may share and adapt SportsDataverse's part of it for any purpose, including commercially, as long as you give credit. Suggested credit: "Data: SportsDataverse (sportsdataverse.org), CC BY 4.0."

The license covers SportsDataverse's rights in the data: how it was collected, cleaned, joined and modeled. It doesn't grant rights a source holds itself, such as league or team names and logos or a provider's own terms, and it doesn't cover betting lines or odds that appear in the data.

How this applies to private research, commercial use and upstream providers' terms: see [DATA-USE.md](https://github.com/sportsdataverse/sportsdataverse-data/blob/main/DATA-USE.md).
