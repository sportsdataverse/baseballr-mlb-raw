# mlb_capture fixtures

- `849817_pregame.json.gz`: `mlb/raw/statsapi/2026/849817.json.gz` at `7a2215e`, byte for byte. The
  2026-10-18 playoff game (Rays at Guardians) was final on the schedule, but this capture says
  `Scheduled` and has no plays. Stage 02 refuses such a feed, so the next run asks again.
- `savant_2024-07-04.csv`: the first 40 rows of `mlb/raw/savant/2024/744834.csv.gz` and of `744912.csv.gz` at
  `83d77b68`, under their shared header: a small version of the day's `/statcast_search/csv` answer.
