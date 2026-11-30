# Weekly kicker stats ingest

Pulls a week of NFL (nflverse) and FBS (CollegeFootballData) kicker game stats and
upserts them into `kicker_players` and `kicker_game_stats`. Each run is logged in
`ingest_runs`. Safe to re-run: every write is an upsert, and nothing is deleted.

```sh
# Latest completed week, both leagues
python -m ingest.run --league all

# A specific week; --dry-run fetches and transforms but writes nothing
python -m ingest.run --league nfl --season 2025 --week 1 --dry-run
python -m ingest.run --league fbs --season 2025 --week 1 --season-type regular
```

Environment variables (locally: `set -a; . ingest/.env; set +a`, the file is git-ignored):

- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`: the project's secret key (`sb_secret_...`) or legacy service role key. Never in app code.
- `CFBD_API_KEY`: free key from collegefootballdata.com/key. FBS only.

Tests use saved fixtures and no network:

```sh
python -m pytest ingest/tests     # or: python3 -m unittest discover -s ingest/tests -t .
```

The CFBD fixture is shaped from the API's documented response, not captured live.
Check it against a real response the first time the job runs.
