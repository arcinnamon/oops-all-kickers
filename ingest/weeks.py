"""Resolve the most recent completed week for each league."""

import csv
import io
from datetime import datetime

from . import fbs, net

NFL_SCHEDULE_URL = "https://github.com/nflverse/nflverse-data/releases/download/schedules/games.csv"


def latest_nfl_week(schedule_csv):
    """(season, week, season_type) of the latest week in the latest season where
    every game has a score."""
    weeks = {}
    for g in csv.DictReader(io.StringIO(schedule_csv)):
        key = (int(g["season"]), int(g["week"]))
        scored = g["home_score"] not in ("", "NA") and g["away_score"] not in ("", "NA")
        done, _ = weeks.get(key, (True, None))
        weeks[key] = (done and scored, "regular" if g["game_type"] == "REG" else "postseason")
    complete = [(s, w, t) for (s, w), (done, t) in weeks.items() if done]
    if not complete:
        raise ValueError("no completed NFL week in the schedule")
    season = max(s for s, _, _ in complete)
    return max((c for c in complete if c[0] == season), key=lambda c: c[1])


def latest_fbs_week(calendar, now):
    """(season, week, season_type) of the latest CFBD calendar week that has ended."""
    ended = [w for w in calendar if datetime.fromisoformat(w["endDate"]) < now]
    if not ended:
        raise ValueError("no completed FBS week in the calendar")
    w = max(ended, key=lambda w: datetime.fromisoformat(w["endDate"]))
    return int(w["season"]), int(w["week"]), w["seasonType"]


def resolve(league, now, cfbd_key=None):
    if league == "nfl":
        return latest_nfl_week(net.request(NFL_SCHEDULE_URL))
    # The FBS season starts in late August; January bowls belong to the prior year.
    year = now.year if now.month >= 8 else now.year - 1
    return latest_fbs_week(fbs._get("/calendar", {"year": year}, cfbd_key), now)
