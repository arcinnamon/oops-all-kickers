import json
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest import mock

from ingest import db, net, run

ROW = {
    "kicker": {"league": "nfl", "source": "nflverse", "source_player_id": "p1", "full_name": "K", "team": "BUF"},
    "stats": {"league": "nfl", "game_id": "g1", "fg_made": 1, "raw": {}},
}
ENV = {"SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "sb_secret_x", "CFBD_API_KEY": "c"}


class FakeDb:
    def __init__(self, *_):
        self.runs = []
        self.written = []

    def start_run(self, *key):
        self.runs.append([key, "running", None])
        return len(self.runs)

    def finish_run(self, run_id, status, rows_upserted=None, error=None):
        self.runs[run_id - 1][1:] = [status, rows_upserted]

    def write(self, rows):
        self.written += rows
        return len(rows)


def quiet(fn):
    with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
        return fn()


class RunTest(unittest.TestCase):
    def test_one_league_failing_does_not_stop_the_other(self):
        fake = FakeDb()

        def fetch_rows(league, *_):
            if league == "fbs":
                raise RuntimeError("HTTP 401")
            return [ROW]

        with mock.patch.object(run, "Db", return_value=fake), mock.patch.object(run, "fetch_rows", fetch_rows):
            code = quiet(lambda: run.main(["--league", "all", "--season", "2025", "--week", "1"], env=ENV))
        self.assertEqual(code, 1)
        self.assertEqual(fake.runs, [
            [("nfl", 2025, "regular", 1), "success", 1],
            [("fbs", 2025, "regular", 1), "failed", None],
        ])

    def test_empty_week_fails(self):
        fake = FakeDb()
        with mock.patch.object(run, "Db", return_value=fake), \
                mock.patch.object(run.nfl, "fetch", return_value="player_id\n"), \
                mock.patch.object(run.nfl, "parse", return_value=[]):
            code = quiet(lambda: run.main(["--league", "nfl", "--season", "2025", "--week", "1"], env=ENV))
        self.assertEqual(code, 1)
        self.assertEqual(fake.runs[0][1], "failed")

    def test_dry_run_writes_nothing(self):
        with mock.patch.object(run, "Db") as db_cls, mock.patch.object(run, "fetch_rows", return_value=[ROW]):
            out = StringIO()
            with redirect_stdout(out):
                code = run.main(["--league", "nfl", "--season", "2025", "--week", "1", "--dry-run"], env={})
        self.assertEqual(code, 0)
        db_cls.assert_not_called()
        self.assertIn("1 kicker rows", out.getvalue())

    def test_season_and_week_go_together(self):
        with self.assertRaises(SystemExit):
            quiet(lambda: run.parse_args(["--league", "nfl", "--season", "2025"]))


class DbTest(unittest.TestCase):
    def test_upserts_kickers_then_stats_with_their_ids(self):
        calls = []

        def fake_request(url, method, headers, body):
            calls.append((url, headers, body))
            if "kicker_players" in url:
                return json.dumps([{"id": 7, "source": "nflverse", "source_player_id": "p1"}])
            return ""

        d = db.Db("https://x.supabase.co/", "sb_secret_x", request=fake_request)
        self.assertEqual(d.write([ROW, ROW]), 2)
        players, stats = calls
        self.assertIn("kicker_players?on_conflict=source,source_player_id", players[0])
        self.assertEqual(len(players[2]), 1)  # deduplicated
        self.assertIn("resolution=merge-duplicates", players[1]["Prefer"])
        self.assertNotIn("Authorization", players[1])  # sb_secret_ keys go in apikey only
        self.assertIn("kicker_game_stats?on_conflict=kicker_id,game_id", stats[0])
        self.assertEqual([s["kicker_id"] for s in stats[2]], [7, 7])

    def test_batches_of_500(self):
        sizes = []

        def fake_request(url, method, headers, body):
            sizes.append(len(body))
            if "kicker_players" not in url:
                return ""
            return json.dumps([{"id": i, "source": k["source"], "source_player_id": k["source_player_id"]} for i, k in enumerate(body)])

        rows = [{"kicker": {**ROW["kicker"], "source_player_id": f"p{i}"}, "stats": ROW["stats"]} for i in range(1200)]
        d = db.Db("https://x.supabase.co", "legacy.jwt", request=fake_request)
        self.assertEqual(d.write(rows), 1200)
        self.assertEqual(sizes, [500, 500, 200, 500, 500, 200])
        self.assertEqual(d.headers["Authorization"], "Bearer legacy.jwt")


class NetTest(unittest.TestCase):
    def test_retries_network_errors_with_backoff(self):
        waits = []
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
            with self.assertRaises(urllib.error.URLError):
                net.request("https://example.test", sleep=waits.append)
        self.assertEqual(waits, [2, 8, 30])

    def test_client_errors_fail_at_once(self):
        waits = []
        err = urllib.error.HTTPError("https://example.test", 401, "no", {}, StringIO(""))
        err.read = lambda: b"bad key"
        with mock.patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaisesRegex(RuntimeError, "HTTP 401"):
                net.request("https://example.test", sleep=waits.append)
        self.assertEqual(waits, [])


if __name__ == "__main__":
    unittest.main()
