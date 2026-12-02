-- Run once in Supabase SQL Editor. The existing GitHub Pages dashboard is public.
-- Never store Alpaca credentials, account identifiers, or raw broker payloads here.
create extension if not exists pgcrypto;

create table if not exists public.strategy_events (
 event_id uuid primary key default gen_random_uuid(),
 strategy text not null check(strategy in ('ORB','VWAP')),
 timestamp_ny timestamptz not null, date date not null, symbol text not null default '',
 event text not null, side text not null default '', qty numeric, entry numeric, stop numeric,
 target numeric, note text not null default '', created_at timestamptz not null default now()
);
create index if not exists strategy_events_timestamp_idx on public.strategy_events(timestamp_ny desc);
create index if not exists strategy_events_strategy_date_idx on public.strategy_events(strategy,date desc);

create table if not exists public.dashboard_records (
 id uuid primary key default gen_random_uuid(),
 record_type text not null check(record_type in ('trades','positions','accounts')),
 strategy text not null check(strategy in ('ORB','VWAP')),
 record_key text not null, payload jsonb not null, updated_at timestamptz not null default now(),
 unique(record_type,strategy,record_key)
);
create index if not exists dashboard_records_type_strategy_idx on public.dashboard_records(record_type,strategy);

alter table public.strategy_events enable row level security;
alter table public.dashboard_records enable row level security;

drop policy if exists "Public can read strategy events" on public.strategy_events;
create policy "Public can read strategy events" on public.strategy_events for select to anon,authenticated using(true);
drop policy if exists "Public can read dashboard records" on public.dashboard_records;
create policy "Public can read dashboard records" on public.dashboard_records for select to anon,authenticated using(true);

grant select on public.strategy_events,public.dashboard_records to anon,authenticated;
grant select,insert,update,delete on public.strategy_events,public.dashboard_records to service_role;
-- No browser write policies. Server-side secret/service-role key bypasses RLS.
