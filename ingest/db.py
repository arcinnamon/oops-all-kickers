"""Writes to Supabase through its REST API (PostgREST) with the secret key."""

import json
from datetime import datetime, timezone

from . import net

BATCH = 500


def _now():
    return datetime.now(timezone.utc).isoformat()


class Db:
    def __init__(self, url, key, request=net.request):
        self.base = url.rstrip("/") + "/rest/v1"
        self.headers = {"apikey": key}
        # New-style sb_secret_ keys go in apikey only; legacy service_role JWTs also need Bearer.
        if not key.startswith("sb_"):
            self.headers["Authorization"] = f"Bearer {key}"
        self.request = request

    def _call(self, method, path, body, prefer):
        headers = {**self.headers, "Prefer": prefer}
        text = self.request(f"{self.base}/{path}", method=method, headers=headers, body=body)
        return json.loads(text) if text else None

    def start_run(self, league, season, season_type, week):
        row = {"league": league, "season": season, "season_type": season_type, "week": week}
        return self._call("POST", "ingest_runs?select=id", row, "return=representation")[0]["id"]

    def finish_run(self, run_id, status, rows_upserted=None, error=None):
        body = {"status": status, "finished_at": _now(), "rows_upserted": rows_upserted, "error": error}
        self._call("PATCH", f"ingest_runs?id=eq.{run_id}", body, "return=minimal")

    def _upsert(self, table, on_conflict, rows, select=None):
        path = f"{table}?on_conflict={on_conflict}" + (f"&select={select}" if select else "")
        prefer = "resolution=merge-duplicates," + ("return=representation" if select else "return=minimal")
        out = []
        for i in range(0, len(rows), BATCH):
            out += self._call("POST", path, rows[i : i + BATCH], prefer) or []
        return out

    def write(self, rows):
        """Upserts kickers then their game stats. Returns the number of stat rows written."""
        now = _now()
        kickers = {}
        for r in rows:
            k = r["kicker"]
            kickers[(k["source"], k["source_player_id"])] = {**k, "updated_at": now}
        saved = self._upsert(
            "kicker_players", "source,source_player_id", list(kickers.values()),
            select="id,source,source_player_id",
        )
        ids = {(k["source"], k["source_player_id"]): k["id"] for k in saved}
        stats = [
            {**r["stats"], "kicker_id": ids[(r["kicker"]["source"], r["kicker"]["source_player_id"])], "ingested_at": now}
            for r in rows
        ]
        self._upsert("kicker_game_stats", "kicker_id,game_id", stats)
        return len(stats)
