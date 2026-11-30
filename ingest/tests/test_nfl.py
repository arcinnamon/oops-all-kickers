import unittest
from pathlib import Path

from ingest import nfl

FIXTURE = (Path(__file__).parent / "fixtures" / "nfl_2025_week1.csv").read_text()


class ParseTest(unittest.TestCase):
    def setUp(self):
        self.rows = nfl.parse(FIXTURE, 2025, 1, "regular")
        self.by_name = {r["kicker"]["full_name"]: r for r in self.rows}

    def test_keeps_only_target_week_rows_with_attempts(self):
        # QB row and the week 2 row are dropped; XP-only kicker is kept.
        self.assertEqual(sorted(self.by_name), ["Cairo Santos", "Matt Gay", "Matt Prater"])

    def test_maps_kicker_and_game_fields(self):
        r = self.by_name["Matt Prater"]
        self.assertEqual(r["kicker"], {
            "league": "nfl", "source": "nflverse", "source_player_id": "00-0023853",
            "full_name": "Matt Prater", "team": "BUF",
        })
        s = r["stats"]
        self.assertEqual((s["game_id"], s["team"], s["opponent"]), ("2025_01_BAL_BUF", "BUF", "BAL"))
        self.assertEqual((s["fg_made"], s["fg_att"], s["fg_long"]), (3, 3, 43))
        self.assertEqual((s["pat_made"], s["pat_att"]), (2, 2))
        self.assertEqual(s["fg_made_distances"], [25, 43, 32])
        self.assertEqual(s["season_type"], "regular")

    def test_distance_buckets(self):
        s = self.by_name["Cairo Santos"]["stats"]
        self.assertEqual((s["fg_made"], s["fg_att"]), (1, 2))
        self.assertEqual(s["fg_missed_50_59"], 1)
        self.assertEqual(s["fg_made_60_plus"], 0)

    def test_xp_only_kicker_has_empty_distance_list(self):
        s = self.by_name["Matt Gay"]["stats"]
        self.assertEqual((s["fg_att"], s["pat_made"], s["fg_made_distances"]), (0, 3, []))

    def test_postseason_filter_finds_nothing_in_regular_slice(self):
        self.assertEqual(nfl.parse(FIXTURE, 2025, 1, "postseason"), [])

    def test_missing_column_fails_loudly(self):
        broken = FIXTURE.replace("fg_made_list", "fg_made_lst", 1)
        with self.assertRaisesRegex(ValueError, "fg_made_list"):
            nfl.parse(broken, 2025, 1, "regular")


if __name__ == "__main__":
    unittest.main()
