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


create or replace view public.strategy_daily_performance as
with closed_daily as (
 select strategy,nullif(payload->>'exit_time','')::timestamptz::date as exit_date,
 sum(coalesce(nullif(payload->>'realized_pnl_gross','')::numeric,0)) as realized_pnl_gross,count(*)::bigint as closed_trade_count
 from public.dashboard_records where record_type='trades' and payload->>'status'='closed' and nullif(payload->>'exit_time','') is not null
 group by strategy,nullif(payload->>'exit_time','')::timestamptz::date
), open_counts as (select strategy,count(*)::bigint as open_trade_count from public.dashboard_records where record_type='positions' group by strategy)
select d.strategy,d.exit_date,d.realized_pnl_gross,d.closed_trade_count,coalesce(o.open_trade_count,0)::bigint as open_trade_count from closed_daily d left join open_counts o using(strategy);
grant select on public.strategy_daily_performance to anon,authenticated;

create or replace function public.replace_strategy_positions(p_strategy text,p_rows jsonb)
returns integer language plpgsql set search_path=public as $$
declare inserted_count integer;
begin
 if p_strategy not in ('ORB','VWAP') then raise exception 'Invalid strategy: %',p_strategy; end if;
 if jsonb_typeof(p_rows)<>'array' then raise exception 'p_rows must be a JSON array'; end if;
 delete from public.dashboard_records where record_type='positions' and strategy=p_strategy;
 insert into public.dashboard_records(record_type,strategy,record_key,payload,updated_at)
 select 'positions',p_strategy,row_data->>'trade_id',row_data,now() from jsonb_array_elements(p_rows) as row_data where coalesce(row_data->>'trade_id','')<>'';
 get diagnostics inserted_count=row_count; return inserted_count;
end; $$;
revoke all on function public.replace_strategy_positions(text,jsonb) from public,anon,authenticated;
grant execute on function public.replace_strategy_positions(text,jsonb) to service_role;
