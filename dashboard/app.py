import streamlit as st
from supabase import create_client

st.set_page_config(
    page_title="PranavLok XAU Dashboard",
    page_icon="📈",
    layout="wide",
)

st.title("XAU AUTO BOT")
st.caption("Remote monitoring | OctaFX Demo | H1 Trend + M5 Entry")

# Read Streamlit Cloud Secrets directly. Do not import the local .env client here.
try:
    url = str(st.secrets["SUPABASE_URL"]).strip()
    key = str(st.secrets["SUPABASE_PUBLISHABLE_KEY"]).strip()
except Exception as exc:
    st.error("Supabase Secrets could not be read.")
    st.code(f"{type(exc).__name__}: {exc}")
    st.stop()

# Safe diagnostics: never display the full URL or API key.
st.caption(
    f"Configuration check — URL length: {len(url)}, "
    f"key length: {len(key)}, "
    f"URL ASCII: {url.isascii()}, key ASCII: {key.isascii()}, "
    f"key prefix: {key[:15]}"
)

if not url.startswith("https://") or ".supabase.co" not in url:
    st.error("SUPABASE_URL does not look like a valid Supabase project URL.")
    st.stop()

if not key.startswith("sb_publishable_") and not key.startswith("eyJ"):
    st.error("The configured key does not look like a Supabase Publishable key or legacy anon key.")
    st.stop()

try:
    client = create_client(url, key)
    st.success("Supabase client initialized.")
except Exception as exc:
    st.error("Could not initialize the Supabase client.")
    st.code(f"{type(exc).__name__}: {exc}")
    st.stop()


@st.cache_data(ttl=10)
def get_status():
    response = (
        client.table("bot_live_status")
        .select("*")
        .eq("id", 1)
        .limit(1)
        .execute()
    )
    return response.data[0] if response.data else None


try:
    data = get_status()
except Exception as exc:
    st.error("Supabase database read failed.")
    st.code(f"{type(exc).__name__}: {exc}")
    st.info(
        "If this is an API permission error, verify that bot_live_status "
        "has a SELECT policy for anon users. Do not put the service-role/secret key here."
    )
    st.stop()

if not data:
    st.warning(
        "Supabase connection is working, but no row with id = 1 was returned. "
        "Keep live_signal_monitor.py running on the Windows PC and check bot_live_status."
    )
    st.stop()

st.success("Live data received from Supabase.")
st.caption("Last update (UTC): " + str(data.get("last_update_utc", "Not available")))

if data.get("error_message"):
    st.error("Monitor error: " + str(data["error_message"]))

c1, c2, c3, c4 = st.columns(4)
c1.metric("MT5 Connection", "CONNECTED" if data.get("mt5_connected") else "DISCONNECTED")
c2.metric("Account Mode", data.get("account_mode", "UNKNOWN"))
c3.metric("Symbol", data.get("symbol", "XAUUSD"))
c4.metric("Orders", "DISABLED" if data.get("orders_enabled") is False else "CHECK")

st.divider()
st.subheader("Live Market Status")
a, b, c = st.columns(3)
a.metric("H1 Trend", data.get("trend", "UNKNOWN"))
b.metric("M5 Signal", data.get("signal", "UNKNOWN"))
bid = data.get("price_bid")
c.metric("Bid", f"{bid:.2f}" if isinstance(bid, (int, float)) else "—")

d, e, f = st.columns(3)
ask = data.get("price_ask")
d.metric("Ask", f"{ask:.2f}" if isinstance(ask, (int, float)) else "—")
rsi = data.get("m5_rsi")
e.metric("M5 RSI", f"{rsi:.2f}" if isinstance(rsi, (int, float)) else "—")
macd = data.get("m5_macd")
f.metric("M5 MACD", f"{macd:.4f}" if isinstance(macd, (int, float)) else "—")

st.divider()
st.subheader("Risk Configuration")
x, y, z = st.columns(3)
x.metric("Reference Balance", f'${data.get("risk_reference_balance", 500):,.2f}')
y.metric("Risk per Trade", f'{data.get("risk_percent", 2):.2f}%')
z.metric("Risk Amount", f'${data.get("risk_amount_usd", 10):,.2f}')
p, q = st.columns(2)
p.metric("Stop Loss Distance", f'{data.get("sl_distance", 2):.2f}')
q.metric("Take Profit Distance", f'{data.get("tp_distance", 4):.2f}')

st.caption(
    "Monitoring only. This dashboard does not place, modify, or close trades. "
    "Order execution remains disabled."
)

if st.button("Refresh now"):
    st.cache_data.clear()
    st.rerun()

st.markdown('<meta http-equiv="refresh" content="15">', unsafe_allow_html=True)
