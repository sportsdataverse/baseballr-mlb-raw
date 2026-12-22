# mlb_capture fixtures

- `849817_pregame.json.gz`: `mlb/raw/statsapi/2026/849817.json.gz` at `7a2215e`, byte for byte. The
  2026-10-18 playoff game (Rays at Guardians) was final on the schedule, but this capture says
  `Scheduled` and has no plays. Stage 02 refuses such a feed, so the next run asks again.
