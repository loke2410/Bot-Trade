import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env", override=False)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SECRET_KEY = os.getenv("SUPABASE_SECRET_KEY")

if not SUPABASE_URL or not SUPABASE_SECRET_KEY:
    raise RuntimeError(
        "Supabase credentials missing. Set SUPABASE_URL and SUPABASE_SECRET_KEY "
        "in local .env or hosting secrets."
    )

supabase = create_client(SUPABASE_URL, SUPABASE_SECRET_KEY)
