import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent

load_dotenv(ROOT_DIR / ".env", override=True)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SECRET_KEY = os.getenv("SUPABASE_SECRET_KEY")

print("ENV FILE:", ROOT_DIR / ".env")
print("URL FOUND:", bool(SUPABASE_URL))
print("SECRET KEY FOUND:", bool(SUPABASE_SECRET_KEY))

if not SUPABASE_URL or not SUPABASE_SECRET_KEY:
    raise ValueError("Supabase credentials missing!")