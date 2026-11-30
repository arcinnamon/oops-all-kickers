import copy
import json
import unittest
from pathlib import Path

from ingest import fbs

# Hand-written; shape checked against a live 2025 week 1 /games/players response.
GAMES = json.loads((Path(__file__).parent / "fixtures" / "cfbd_games_players.json").read_text())
FBS_TEAMS = {"Alabama", "Georgia", "Auburn"}


class ParseTest(unittest.TestCase):
    def setUp(self):
        self.rows = fbs.parse(GAMES, FBS_TEAMS, 2025, 1, "regular")
        self.by_name = {r["kicker"]["full_name"]: r for r in self.rows}

    def test_keeps_fbs_kickers_and_skips_fcs_and_team_rows(self):
        self.assertEqual(sorted(self.by_name), ["Kicker One", "Kicker Two"])

    def test_parses_made_attempted_strings(self):
        r = self.by_name["Kicker One"]
        self.assertEqual(r["kicker"], {
            "league": "fbs", "source": "cfbd", "source_player_id": "4870001",
            "full_name": "Kicker One", "team": "Alabama",
        })
        s = r["stats"]
        self.assertEqual((s["fg_made"], s["fg_att"], s["fg_long"]), (2, 3, 47))
        self.assertEqual((s["pat_made"], s["pat_att"]), (5, 5))
        self.assertEqual((s["game_id"], s["opponent"]), ("401752000", "Western Carolina"))
        self.assertEqual(s["raw"]["stats"]["FG"], "2/3")

    def test_no_distance_columns(self):
        s = self.by_name["Kicker Two"]["stats"]
        self.assertNotIn("fg_made_distances", s)
        self.assertEqual((s["fg_att"], s["pat_made"]), (0, 2))

    def test_bad_stat_string_fails_loudly(self):
        games = copy.deepcopy(GAMES)
        games[0]["teams"][0]["categories"][0]["types"][0]["athletes"][0]["stat"] = "2-3"
        with self.assertRaisesRegex(ValueError, "FG stat"):
            fbs.parse(games, FBS_TEAMS, 2025, 1, "regular")

    def test_fetch_sends_bearer_key_and_filters(self):
        calls = []

        def fake_request(url, headers=None, **_):
            calls.append((url, headers))
            return json.dumps([{"school": "Alabama"}] if "/teams/fbs" in url else GAMES)

        original = fbs.net.request
        fbs.net.request = fake_request
        try:
            games, teams = fbs.fetch(2025, 1, "regular", "k3y")
        finally:
            fbs.net.request = original
        self.assertEqual(teams, {"Alabama"})
        self.assertEqual(len(calls), 2)
        self.assertIn("category=kicking", calls[0][0])
        self.assertIn("classification=fbs", calls[0][0])
        self.assertEqual(calls[0][1], {"Authorization": "Bearer k3y"})


if __name__ == "__main__":
    unittest.main()
