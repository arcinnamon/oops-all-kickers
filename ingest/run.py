"""Weekly kicker stats ingest.

    python -m ingest.run --league nfl|fbs|all [--season 2025 --week 1]
                         [--season-type regular|postseason] [--dry-run]

Reads SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY and (for FBS) CFBD_API_KEY from
the environment. Exits non-zero if any league fails.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone

from . import fbs, nfl, weeks
from .db import Db


def fetch_rows(league, season, week, season_type, cfbd_key):
    if league == "nfl":
        rows = nfl.parse(nfl.fetch(season), season, week, season_type)
    else:
        games, teams = fbs.fetch(season, week, season_type, cfbd_key)
        rows = fbs.parse(games, teams, season, week, season_type)
    if not rows:
        raise ValueError(f"no kicker rows for {league} {season} {season_type} week {week}")
    return rows


def run_league(league, args, db, cfbd_key, now):
    if args.season is None:
        season, week, season_type = weeks.resolve(league, now, cfbd_key)
    else:
        season, week, season_type = args.season, args.week, args.season_type
    label = f"{league} {season} {season_type} week {week}"

    if args.dry_run:
        rows = fetch_rows(league, season, week, season_type, cfbd_key)
        print(f"{label}: {len(rows)} kicker rows (dry run, nothing written)")
        sample = {k: v for k, v in rows[0]["stats"].items() if k != "raw"}
        print(json.dumps({"kicker": rows[0]["kicker"]["full_name"], **sample}))
        return

    run_id = db.start_run(league, season, season_type, week)
    try:
        count = db.write(fetch_rows(league, season, week, season_type, cfbd_key))
    except Exception as e:
        db.finish_run(run_id, "failed", error=str(e)[:2000])
        raise
    db.finish_run(run_id, "success", rows_upserted=count)
    print(f"{label}: upserted {count} rows")


def parse_args(argv):
    p = argparse.ArgumentParser(prog="python -m ingest.run")
    p.add_argument("--league", choices=["nfl", "fbs", "all"], required=True)
    p.add_argument("--season", type=int)
    p.add_argument("--week", type=int)
    p.add_argument("--season-type", choices=["regular", "postseason"], default="regular")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args(argv)
    if (args.season is None) != (args.week is None):
        p.error("--season and --week go together")
    return args


def main(argv=None, env=os.environ, now=None):
    args = parse_args(argv)
    now = now or datetime.now(timezone.utc)
    db = None if args.dry_run else Db(env["SUPABASE_URL"], env["SUPABASE_SERVICE_ROLE_KEY"])
    failed = []
    for league in (["nfl", "fbs"] if args.league == "all" else [args.league]):
        try:
            cfbd_key = env.get("CFBD_API_KEY") if league == "fbs" else None
            if league == "fbs" and not cfbd_key:
                raise ValueError("CFBD_API_KEY is not set")
            run_league(league, args, db, cfbd_key, now)
        except Exception as e:
            print(f"{league}: FAILED: {e}", file=sys.stderr)
            failed.append(league)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
