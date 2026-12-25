import os
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env", override=False)


def _secret(name):
    try:
        import streamlit as st
        return st.secrets.get(name)
    except Exception:
        return None


SUPABASE_URL = _secret("SUPABASE_URL") or os.getenv("SUPABASE_URL")

# Streamlit Cloud uses a read-only publishable/anon key.
# Local Windows monitor falls back to the server-side secret key in .env.
SUPABASE_KEY = (
    _secret("SUPABASE_PUBLISHABLE_KEY")
    or _secret("SUPABASE_ANON_KEY")
    or os.getenv("SUPABASE_PUBLISHABLE_KEY")
    or os.getenv("SUPABASE_ANON_KEY")
    or os.getenv("SUPABASE_SECRET_KEY")
)

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError(
        "Missing Supabase credentials. Streamlit Secrets: SUPABASE_URL and "
        "SUPABASE_PUBLISHABLE_KEY (or SUPABASE_ANON_KEY). "
        "Local .env: SUPABASE_URL and SUPABASE_SECRET_KEY."
    )

SUPABASE_URL = str(SUPABASE_URL).strip()
SUPABASE_KEY = str(SUPABASE_KEY).strip()

try:
    SUPABASE_KEY.encode("ascii")
except UnicodeEncodeError as exc:
    raise RuntimeError(
        "Supabase key contains non-ASCII characters. Copy the API key directly "
        "from Supabase Settings > API Keys without labels or extra text."
    ) from exc

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
