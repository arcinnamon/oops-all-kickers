-- Weekly kicker game stats, loaded by the ingest job in ingest/.
-- public.kickers (the ESPN roster table) is left as is; ingest players live in
-- kicker_players, keyed by each source's own player id.
-- The job writes with the secret key, which bypasses RLS, so no write policies.

create table public.kicker_players (
  id bigint generated always as identity primary key,
  league text not null check (league in ('nfl', 'fbs')),
  source text not null check (source in ('nflverse', 'cfbd')),
  source_player_id text not null,
  full_name text not null,
  team text,
  updated_at timestamptz not null default now(),
  unique (source, source_player_id)
);

alter table public.kicker_players enable row level security;

create policy "kicker players are readable by everyone"
  on public.kicker_players for select
  to anon, authenticated
  using (true);

-- One row per kicker per game. Distance columns are null when the source lacks them (FBS).
create table public.kicker_game_stats (
  id bigint generated always as identity primary key,
  kicker_id bigint not null references public.kicker_players (id),
  league text not null check (league in ('nfl', 'fbs')),
  season integer not null,
  season_type text not null check (season_type in ('regular', 'postseason')),
  week integer not null,
  game_id text not null,
  team text,
  opponent text,
  fg_made integer not null default 0,
  fg_att integer not null default 0,
  fg_blocked integer,
  fg_long integer,
  fg_made_0_19 integer,
  fg_made_20_29 integer,
  fg_made_30_39 integer,
  fg_made_40_49 integer,
  fg_made_50_59 integer,
  fg_made_60_plus integer,
  fg_missed_0_19 integer,
  fg_missed_20_29 integer,
  fg_missed_30_39 integer,
  fg_missed_40_49 integer,
  fg_missed_50_59 integer,
  fg_missed_60_plus integer,
  fg_made_distances integer[],
  pat_made integer not null default 0,
  pat_att integer not null default 0,
  raw jsonb not null,
  ingested_at timestamptz not null default now(),
  unique (kicker_id, game_id)
);

create index kicker_game_stats_league_season_week_idx
  on public.kicker_game_stats (league, season, week);

alter table public.kicker_game_stats enable row level security;

create policy "kicker game stats are readable by everyone"
  on public.kicker_game_stats for select
  to anon, authenticated
  using (true);

-- Run log. RLS on with no policies: only the secret key can read or write it.
create table public.ingest_runs (
  id bigint generated always as identity primary key,
  league text not null check (league in ('nfl', 'fbs')),
  season integer not null,
  season_type text not null check (season_type in ('regular', 'postseason')),
  week integer not null,
  started_at timestamptz not null default now(),
  finished_at timestamptz,
  status text not null default 'running' check (status in ('running', 'success', 'failed')),
  rows_upserted integer,
  error text
);

alter table public.ingest_runs enable row level security;
