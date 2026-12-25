-- Run once in Supabase Dashboard > SQL Editor.
create table if not exists public.bot_live_status (
    id bigint primary key,
    symbol text,
    account_mode text,
    mt5_connected boolean default false,
    account_balance numeric,
    account_currency text,
    trend text,
    signal text,
    price_bid numeric,
    price_ask numeric,
    h1_candle_utc timestamptz,
    m5_candle_utc timestamptz,
    m5_rsi numeric,
    m5_macd numeric,
    m5_macd_signal numeric,
    risk_reference_balance numeric default 500,
    risk_percent numeric default 2,
    risk_amount_usd numeric default 10,
    sl_distance numeric default 2,
    tp_distance numeric default 4,
    orders_enabled boolean default false,
    last_update_utc timestamptz,
    error_message text
);

alter table public.bot_live_status enable row level security;

-- Read access for the dashboard using Supabase anon/publishable key.
drop policy if exists "public read bot live status" on public.bot_live_status;
create policy "public read bot live status"
on public.bot_live_status for select
to anon, authenticated
using (true);

-- The monitor writes with the server-side secret key kept only on the PC/hosting secrets.
