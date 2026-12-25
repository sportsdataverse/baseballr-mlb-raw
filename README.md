# **baseballr-mlb-raw** <a href='https://billpetti.github.io/baseballr/'><img alt="baseballr hex logo" src='https://raw.githubusercontent.com/BillPetti/baseballr/master/logo.png' align="right" width="20%" min-width="100px"/></a>

**Raw MLB games as the league and Baseball Savant send them: completed regular-season and postseason games since 1988 (all but 35 from 2000), one gzipped file per game.**

<!-- badges: start -->

[![tests](https://img.shields.io/github/actions/workflow/status/sportsdataverse/baseballr-mlb-raw/tests.yml?branch=main&label=tests&logo=github&style=for-the-badge)](https://github.com/sportsdataverse/baseballr-mlb-raw/actions/workflows/tests.yml?query=branch%3Amain)
[![season capture](https://img.shields.io/github/actions/workflow/status/sportsdataverse/baseballr-mlb-raw/season_capture.yml?branch=main&label=season%20capture&logo=github&style=for-the-badge)](https://github.com/sportsdataverse/baseballr-mlb-raw/actions/workflows/season_capture.yml?query=branch%3Amain)
[![License: CC BY 4.0](https://img.shields.io/badge/License-CC%20BY%204.0-blue.svg?style=for-the-badge)](https://github.com/sportsdataverse/baseballr-mlb-raw/blob/main/LICENSE)
[![Contributors](https://img.shields.io/github/contributors/sportsdataverse/baseballr-mlb-raw?style=for-the-badge)](https://github.com/sportsdataverse/baseballr-mlb-raw/graphs/contributors)
[![GitHub stars](https://img.shields.io/github/stars/sportsdataverse/baseballr-mlb-raw?logo=github&style=for-the-badge)](https://github.com/sportsdataverse/baseballr-mlb-raw)
[![X Follow](https://img.shields.io/twitter/follow/SportsDataverse?color=blue&label=%40SportsDataverse&logo=x&style=for-the-badge)](https://x.com/SportsDataverse)

<!-- badges: end -->

This repository only saves what two sources answer: the **MLB Stats API** `feed/live` payload and the
**Baseball Savant** per-game Statcast export. It adds a schedule and a manifest for each season. It does no
reshaping and no modeling, and it publishes no release files.

If you want tables of games, plays or pitches, you don't need this repository. Load them with
[`baseballr`](https://billpetti.github.io/baseballr/) or
[`sportsdataverse-py`](https://py.sportsdataverse.org), or start at
[`baseballr-data`](https://github.com/sportsdataverse/baseballr-data).

## **Pipeline diagram**

```mermaid
flowchart LR
  A[statsapi.mlb.com] -->|stage 01: schedule| M[mlb/raw/manifest]
  M -->|stage 02: feed/live per game| R[mlb/raw/statsapi]
  M -->|stage 03: Statcast per game| V[mlb/raw/savant]
  S[baseballsavant.mlb.com] --> V
  R --> D[baseballr-data]
  V --> D
  D -->|release upload| E[sportsdataverse-data<br/>releases]
```

Stage 01 runs first. It lists the season's games and writes the manifest, which is the work list for the other two.

## **What it produces**

| Stage | What it saves | Path under `mlb/raw/` | First season |
|---|---|---|---|
| `mlb_raw_01_schedule_scrape.py` | The season's schedule feed | `schedule/{season}.json.gz` | 1988 |
| `mlb_raw_01_schedule_scrape.py` | Manifest: one row per scheduled game, with the path, size and SHA-256 of each saved file | `manifest/{season}.csv` | 1988 |
| `mlb_raw_01_schedule_scrape.py` | One row per season, with counts and bytes | `manifest/index.csv` | 1988 |
| `mlb_raw_02_statsapi_scrape.py` | MLB Stats API `feed/live` for each game | `statsapi/{season}/{game_pk}.json.gz` | 1988 |
| `mlb_raw_03_savant_scrape.py` | Baseball Savant pitches for each game | `savant/{season}/{game_pk}.csv.gz` | 2008 |

Seasons are calendar years, and `game_pk` is MLB's own game id.

### **Coverage by season**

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

## **Usage**

### **Read a game without cloning**

The files add up to about 8.8 GB, so read them one at a time over HTTP.

```python
import gzip
import io
import json

import pandas as pd
import requests

base = "https://raw.githubusercontent.com/sportsdataverse/baseballr-mlb-raw/main/mlb/raw/"

games = pd.read_csv(base + "manifest/2024.csv")
saved = games.dropna(subset=["statsapi_path", "savant_path"])
game = saved.iloc[0]

feed = json.loads(gzip.decompress(requests.get(base + game["statsapi_path"], timeout=60).content))
pitches = pd.read_csv(
    io.BytesIO(requests.get(base + game["savant_path"], timeout=60).content), compression="gzip"
)
```

- **The manifest says what exists.** Read `manifest/index.csv` to find the seasons, then `manifest/{season}.csv` for
  the games. Its paths are relative to `mlb/raw/`, and a game that wasn't saved has no path.
- **Don't build addresses from the schedule.** It lists every scheduled game, 2,959 in 2024, while 2,472 were saved.
  Spring training, exhibitions and games that never finished are left out on purpose.
- Each saved file has its SHA-256 in the manifest, so you can check a download.

### **Run a capture**

```sh
uv sync --dev                                                 # once
bash scripts/run_mlb_01_schedule_scrape.sh --season 2024      # schedule and manifest
bash scripts/run_mlb_02_statsapi_scrape.sh --season 2024      # MLB Stats API games
bash scripts/run_mlb_03_savant_scrape.sh   --season 2024      # Baseball Savant games
```

These write files and nothing else. Git is touched only when you ask for it.

| Option | Stages | What it does |
|---|---|---|
| `--limit N` | 02, 03 | Stop after N games (stage 02) or N days (stage 03) |
| `--min-age-days N` | 02, 03 | Leave out games younger than N days, which both sources may still correct |
| `--root DIR` | all | Use another capture folder. `SDV_MLB_RAW_ROOT` does the same |
| `--force` | all | Fetch again what is already saved |
| `--commit` | 01 | Commit the schedule and the manifest |
| `--commit-every N` | 02, 03 | Commit as the run goes |
| `--push` | all | Push those commits. Needs `--commit` or `--commit-every` |

| Setting | Default | What it does |
|---|---|---|
| `SDV_MLB_RAW_STATSAPI_SLEEP` | `0.15` | Seconds to wait between MLB Stats API requests |
| `SDV_MLB_RAW_SAVANT_SLEEP` | `1.0` | Seconds to wait between Baseball Savant requests |

- To resume, run the same command again. A game is fetched when its file is missing or too small.
- Saving an unchanged answer again gives the same bytes, so a repeated run leaves nothing to commit.

[`RUNBOOK.md`](RUNBOOK.md) is the full operator guide.

## **Repository layout**

<!-- BEGIN GENERATED: layout -->

```
baseballr-mlb-raw/
├── docs/   # explainers, model reports and dataset docs
├── mlb/
│   └── raw/
├── python/   # Python pipeline stages, numbered in build order
│   ├── mlb_raw/
│   ├── mlb_raw_01_schedule_scrape.py
│   ├── mlb_raw_02_statsapi_scrape.py
│   └── mlb_raw_03_savant_scrape.py
├── scripts/   # bash drivers (the daily/weekly entry points)
│   ├── _env.sh
│   ├── _reconcile_statsapi.py
│   ├── compare_capture.py
│   ├── run_mlb_01_schedule_scrape.sh
│   ├── run_mlb_02_statsapi_scrape.sh
│   ├── run_mlb_03_savant_scrape.sh
│   └── run_mlb_migrate_statsapi.sh
└── tests/   # test suite
    ├── fixtures/
    ├── test_mlb_raw_contract.py
    └── test_mlb_raw_stages.py
```

<!-- END GENERATED: layout -->

## **Reports & explainers**

<!-- BEGIN GENERATED: reports -->

| Report | What it is | Last updated |
|---|---|---|
| _none yet_ | — | — |

<!-- END GENERATED: reports -->

- [`docs/mlb-raw-layer.md`](docs/mlb-raw-layer.md): how a payload is checked before it is saved, the manifest columns,
  Savant's 25,000-row limit, and what `baseballr-data` can rely on.
- [`RUNBOOK.md`](RUNBOOK.md): run order, settings, guards and backfills.

## **Automation & status**

| Workflow | When it runs | What it does |
|---|---|---|
| `season_capture.yml` | Tuesdays at 12:00 UTC, January to November, for the 2027 season. By hand for any season | Refreshes the schedule, then saves the finished games that are at least seven days old |
| `savant_backfill.yml` | By hand | Stage 03 for past seasons |
| `tests.yml` | Pushes, pull requests and by hand | Offline tests, ruff and a syntax check of `scripts/` |

The weekly run stops with an error in any year but 2027, because the repository has no room for another season.

<!-- BEGIN GENERATED: status -->

| workflow | schedule | last run |
|---|---|---|
| [![savant_backfill.yml](https://github.com/sportsdataverse/baseballr-mlb-raw/actions/workflows/savant_backfill.yml/badge.svg)](https://github.com/sportsdataverse/baseballr-mlb-raw/actions/workflows/savant_backfill.yml) | on dispatch | 2026-12-22 |
| [![season_capture.yml](https://github.com/sportsdataverse/baseballr-mlb-raw/actions/workflows/season_capture.yml/badge.svg)](https://github.com/sportsdataverse/baseballr-mlb-raw/actions/workflows/season_capture.yml) | Tuesdays 12:00 UTC in Jan-Nov | 2026-12-25 |
| [![tests.yml](https://github.com/sportsdataverse/baseballr-mlb-raw/actions/workflows/tests.yml/badge.svg)](https://github.com/sportsdataverse/baseballr-mlb-raw/actions/workflows/tests.yml) | on push / PR / dispatch | 2026-12-25 |

<!-- END GENERATED: status -->

## **Consumers**

[`baseballr-data`](https://github.com/sportsdataverse/baseballr-data) can rebuild its models offline from these files,
through its `SDV_MLB_RAW_ROOT` setting.

Related repositories:

- [baseballr-data (builds and publishes the baseball datasets)](https://github.com/sportsdataverse/baseballr-data)
- [sportsdataverse-data (holds the release files)](https://github.com/sportsdataverse/sportsdataverse-data)
- [baseballr (R package that loads them)](https://github.com/billpetti/baseballr)
- [sportsdataverse-py (Python package that loads them)](https://github.com/sportsdataverse/sportsdataverse-py)

## **Stage inventory**

Every numbered stage in `python/`, in the order to run them:

- `python/mlb_raw_01_schedule_scrape.py`, launched by `scripts/run_mlb_01_schedule_scrape.sh`
- `python/mlb_raw_02_statsapi_scrape.py`, launched by `scripts/run_mlb_02_statsapi_scrape.sh`
- `python/mlb_raw_03_savant_scrape.py`, launched by `scripts/run_mlb_03_savant_scrape.sh`

The code behind them is in `python/mlb_raw/`.

## **Maintainer setup**

```sh
uv sync --frozen --dev
uv run --no-sync pytest -q                 # offline: no test calls a source
uv run --no-sync ruff check python tests
(for f in scripts/*.sh; do bash -n "$f" || exit 1; done)
```

- No proxy and no credentials are needed: both sources are fetched directly.
- `season_capture.yml` and `savant_backfill.yml` share one queue, so only one of them asks Savant and pushes at a time.
- A dry run of `season_capture.yml` saves to a scratch folder and compares each game with the stored one.

## **The SportsDataverse**

`baseballr-mlb-raw` is part of the [SportsDataverse](https://sportsdataverse.org/), a set of
open-source packages for sports data. It keeps the raw per-game MLB files that the cleaned baseball datasets can be rebuilt from.

| Package | Sport / Scope |
|---|---|
| [**cfbfastR**](https://cfbfastR.sportsdataverse.org/) | College football |
| [**hoopR**](https://hoopR.sportsdataverse.org/) | Men's basketball (NBA and NCAA) |
| [**wehoop**](https://wehoop.sportsdataverse.org/) | Women's basketball (WNBA and NCAA) |
| [**fastRhockey**](https://fastRhockey.sportsdataverse.org/) | Hockey (NHL and PWHL) |
| [**baseballr**](https://billpetti.github.io/baseballr/) | Baseball (MLB, MiLB, NCAA) |
| [**softballR**](https://github.com/sportsdataverse/softballR) | College softball |
| [**oddsapiR**](https://oddsapiR.sportsdataverse.org/) | Sports betting odds |
| [**recruitR**](https://recruitR.sportsdataverse.org/) | College football recruiting |
| [**usfootballR**](https://usfootballR.sportsdataverse.org/) | US soccer |
| [**cfbseedR**](https://cfbseedR.sportsdataverse.org/) · [**cfb4th**](https://cfb4th.sportsdataverse.org/) | CFB playoff simulation · fourth-down decisions |
| [**cfbplotR**](https://cfbplotR.sportsdataverse.org/) · [**sdvplotR**](https://sdvplotR.sportsdataverse.org/) · [**sportyR**](https://sportyR.sportsdataverse.org/) | Logos, colors, tables · playing surfaces |
| [**sportsdataverse-R**](https://r.sportsdataverse.org/) | Umbrella R metapackage |
| [**sportsdataverse-py**](https://py.sportsdataverse.org/) · [**sportsdataverse.js**](https://js.sportsdataverse.org/) | Python and Node.js |

See the full ecosystem at [sportsdataverse.org](https://sportsdataverse.org/).

## **Follow the [SportsDataverse](https://x.com/SportsDataverse) on X and star this repo**

[![X Follow](https://img.shields.io/twitter/follow/SportsDataverse?color=blue&label=%40SportsDataverse&logo=x&style=for-the-badge)](https://x.com/SportsDataverse)

[![GitHub stars](https://img.shields.io/github/stars/sportsdataverse/baseballr-mlb-raw.svg?color=eee&logo=github&style=for-the-badge&label=Star%20baseballr--mlb--raw&maxAge=2592000)](https://github.com/sportsdataverse/baseballr-mlb-raw)

## **Our Authors**

- [Saiem Gilani](https://x.com/saiemgilani)
  <a href="https://x.com/saiemgilani" target="blank"><img src="https://img.shields.io/twitter/follow/saiemgilani?color=blue&label=%40saiemgilani&logo=x&style=for-the-badge" alt="@saiemgilani" /></a>
  <a href="https://github.com/saiemgilani" target="blank"><img src="https://img.shields.io/github/followers/saiemgilani?color=eee&logo=Github&style=for-the-badge" alt="@saiemgilani" /></a>

## **Code of Conduct**

This project has a [Code of Conduct](CODE_OF_CONDUCT.md). By contributing, you agree to follow it.

## **Citations**

To cite this data in publications, please use:

```bibtex
@misc{baseballr_mlb_raw,
  author = {Gilani, Saiem},
  title = {baseballr-mlb-raw: raw MLB Stats API and Baseball Savant files for the SportsDataverse},
  url = {https://github.com/sportsdataverse/baseballr-mlb-raw},
  year = {2026}
}
```

## **License**

The data in this repository and its releases is licensed under the [Creative Commons Attribution 4.0 International license (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/); see [LICENSE](LICENSE). You may share and adapt SportsDataverse's part of it for any purpose, including commercially, as long as you give credit. Suggested credit: "Data: SportsDataverse (sportsdataverse.org), CC BY 4.0."

The license covers SportsDataverse's rights in the data: how it was collected, cleaned, joined and modeled. It doesn't grant rights a source holds itself, such as league or team names and logos or a provider's own terms, and it doesn't cover betting lines or odds that appear in the data.

How this applies to private research, commercial use and upstream providers' terms: see [DATA-USE.md](https://github.com/sportsdataverse/sportsdataverse-data/blob/main/DATA-USE.md).
