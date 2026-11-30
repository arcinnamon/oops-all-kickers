import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

describe("kicker stats migration", () => {
  const sql = readFileSync("supabase/migrations/20261130120000_kicker_stats.sql", "utf8")
    .toLowerCase()
    .replace(/--.*$/gm, "");

  it("does not touch the existing kickers table", () => {
    expect(sql).not.toMatch(/public\.kickers\b/);
  });

  it("creates the three tables with RLS enabled", () => {
    for (const table of ["kicker_players", "kicker_game_stats", "ingest_runs"]) {
      expect(sql).toContain(`create table public.${table} (`);
      expect(sql).toContain(`alter table public.${table} enable row level security;`);
    }
  });

  it("has the upsert keys the ingest job relies on", () => {
    expect(sql).toContain("unique (source, source_player_id)");
    expect(sql).toContain("unique (kicker_id, game_id)");
  });

  it("allows public reads of players and stats only", () => {
    const policies = [...sql.matchAll(/create policy[\s\S]*?;/g)].map((m) => m[0]);
    expect(policies).toHaveLength(2);
    for (const p of policies) {
      expect(p).toContain("for select");
      expect(p).not.toContain("ingest_runs");
    }
  });
});
