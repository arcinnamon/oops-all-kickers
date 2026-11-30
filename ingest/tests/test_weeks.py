import unittest
from datetime import datetime, timezone

from ingest import weeks

SCHEDULE = """game_id,season,game_type,week,away_team,away_score,home_team,home_score
2025_18_A_B,2025,REG,18,A,10,B,20
2025_19_A_B,2025,WC,19,A,17,B,14
2025_20_C_D,2025,DIV,20,C,21,D,24
2025_20_E_F,2025,DIV,20,E,NA,F,NA
2026_01_A_B,2026,REG,1,A,NA,B,NA
"""


class NflTest(unittest.TestCase):
    def test_latest_week_with_every_game_scored(self):
        self.assertEqual(weeks.latest_nfl_week(SCHEDULE), (2025, 19, "postseason"))

    def test_regular_season(self):
        regular = SCHEDULE.replace("WC", "REG").split("2025_20_C_D")[0]
        self.assertEqual(weeks.latest_nfl_week(regular), (2025, 19, "regular"))

    def test_nothing_complete(self):
        with self.assertRaises(ValueError):
            weeks.latest_nfl_week(SCHEDULE.splitlines()[0] + "\n2026_01_A_B,2026,REG,1,A,NA,B,NA\n")


class FbsTest(unittest.TestCase):
    CALENDAR = [
        {"season": 2025, "week": 13, "seasonType": "regular", "startDate": "2025-11-17T00:00:00.000Z", "endDate": "2025-11-23T07:59:00.000Z"},
        {"season": 2025, "week": 14, "seasonType": "regular", "startDate": "2025-11-24T00:00:00.000Z", "endDate": "2025-11-30T07:59:00.000Z"},
        {"season": 2025, "week": 1, "seasonType": "postseason", "startDate": "2025-12-13T00:00:00.000Z", "endDate": "2026-01-20T07:59:00.000Z"},
    ]

    def test_latest_ended_week(self):
        now = datetime(2025, 12, 2, 14, tzinfo=timezone.utc)
        self.assertEqual(weeks.latest_fbs_week(self.CALENDAR, now), (2025, 14, "regular"))

    def test_postseason_after_bowls(self):
        now = datetime(2026, 1, 21, 14, tzinfo=timezone.utc)
        self.assertEqual(weeks.latest_fbs_week(self.CALENDAR, now), (2025, 1, "postseason"))


if __name__ == "__main__":
    unittest.main()
