"""NFL kicker stats from the nflverse stats_player release."""

import csv
import io

from . import net

STATS_URL = (
    "https://github.com/nflverse/nflverse-data/releases/download/"
    "stats_player/stats_player_week_{season}.csv"
)
SEASON_TYPES = {"regular": "REG", "postseason": "POST"}
BUCKETS = ["0_19", "20_29", "30_39", "40_49", "50_59"]

REQUIRED = [
    "player_id", "player_display_name", "season", "week", "season_type", "game_id",
    "team", "opponent_team", "fg_made", "fg_att", "fg_blocked", "fg_long",
    *[f"fg_{kind}_{b}" for kind in ("made", "missed") for b in BUCKETS + ["60_"]],
    "fg_made_list", "pat_made", "pat_att",
]


def fetch(season):
    return net.request(STATS_URL.format(season=season))


def _int(value):
    return None if value in ("", "NA", None) else int(float(value))


def parse(text, season, week, season_type):
    """Rows for one week, as {"kicker": ..., "stats": ...}. Keeps anyone with a
    field goal or extra point attempt, not just position K."""
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"nflverse file is missing columns: {', '.join(missing)}")

    rows = []
    for r in reader:
        if (_int(r["season"]), _int(r["week"]), r["season_type"]) != (
            season, week, SEASON_TYPES[season_type],
        ):
            continue
        if not (_int(r["fg_att"]) or _int(r["pat_att"])):
            continue
        stats = {
            "league": "nfl",
            "season": season,
            "season_type": season_type,
            "week": week,
            "game_id": r["game_id"],
            "team": r["team"],
            "opponent": r["opponent_team"],
            "fg_made": _int(r["fg_made"]) or 0,
            "fg_att": _int(r["fg_att"]) or 0,
            "fg_blocked": _int(r["fg_blocked"]),
            "fg_long": _int(r["fg_long"]),
            "fg_made_distances": [int(d) for d in r["fg_made_list"].split(";") if d not in ("", "NA")],
            "pat_made": _int(r["pat_made"]) or 0,
            "pat_att": _int(r["pat_att"]) or 0,
            "raw": r,
        }
        for kind in ("made", "missed"):
            for b in BUCKETS:
                stats[f"fg_{kind}_{b}"] = _int(r[f"fg_{kind}_{b}"])
            stats[f"fg_{kind}_60_plus"] = _int(r[f"fg_{kind}_60_"])
        rows.append({
            "kicker": {
                "league": "nfl",
                "source": "nflverse",
                "source_player_id": r["player_id"],
                "full_name": r["player_display_name"],
                "team": r["team"],
            },
            "stats": stats,
        })
    return rows
