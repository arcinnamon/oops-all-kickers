"""FBS kicker stats from the CollegeFootballData API (box score totals only)."""

import json
import urllib.parse

from . import net

API = "https://api.collegefootballdata.com"


def _get(path, params, api_key):
    url = f"{API}{path}?{urllib.parse.urlencode(params)}"
    return json.loads(net.request(url, headers={"Authorization": f"Bearer {api_key}"}))


def fetch(season, week, season_type, api_key):
    """Returns (games, fbs_team_names). Two API calls."""
    games = _get("/games/players", {
        "year": season, "week": week, "seasonType": season_type,
        "category": "kicking", "classification": "fbs",
    }, api_key)
    teams = {t["school"] for t in _get("/teams/fbs", {"year": season}, api_key)}
    return games, teams


def _made_att(value, label):
    try:
        made, att = (int(x) for x in value.split("/"))
    except (AttributeError, ValueError):
        raise ValueError(f"CFBD {label} stat is not made/att: {value!r}") from None
    return made, att


def parse(games, fbs_teams, season, week, season_type):
    """Rows as {"kicker": ..., "stats": ...}, for FBS teams' kickers only
    (games against FCS opponents also list the FCS kicker)."""
    if not isinstance(games, list):
        raise ValueError("CFBD /games/players did not return a list")
    rows = []
    for game in games:
        teams = game["teams"]
        for team in teams:
            if team["team"] not in fbs_teams:
                continue
            opponent = next((t["team"] for t in teams if t is not team), None)
            by_athlete = {}
            for category in team["categories"]:
                if category["name"] != "kicking":
                    continue
                for stat_type in category["types"]:
                    for a in stat_type["athletes"]:
                        # CFBD lists a "Team" pseudo-athlete with a non-positive id.
                        if not str(a["id"]).isdigit() or int(a["id"]) <= 0:
                            continue
                        entry = by_athlete.setdefault(str(a["id"]), {"name": a["name"], "stats": {}})
                        entry["stats"][stat_type["name"]] = a["stat"]

            for athlete_id, entry in by_athlete.items():
                s = entry["stats"]
                fg_made, fg_att = _made_att(s["FG"], "FG") if "FG" in s else (0, 0)
                pat_made, pat_att = _made_att(s["XP"], "XP") if "XP" in s else (0, 0)
                if not (fg_att or pat_att):
                    continue
                long_ = s.get("LONG")
                rows.append({
                    "kicker": {
                        "league": "fbs",
                        "source": "cfbd",
                        "source_player_id": athlete_id,
                        "full_name": entry["name"],
                        "team": team["team"],
                    },
                    "stats": {
                        "league": "fbs",
                        "season": season,
                        "season_type": season_type,
                        "week": week,
                        "game_id": str(game["id"]),
                        "team": team["team"],
                        "opponent": opponent,
                        "fg_made": fg_made,
                        "fg_att": fg_att,
                        "fg_long": int(long_) if long_ and long_.isdigit() else None,
                        "pat_made": pat_made,
                        "pat_att": pat_att,
                        "raw": {"game_id": game["id"], "team": team["team"], "athlete": entry["name"], "stats": s},
                    },
                })
    return rows
