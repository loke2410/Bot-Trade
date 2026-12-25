XAU AUTO BOT - SUPABASE + MOBILE DASHBOARD MONITOR (NO ORDERS)

1) Copy dashboard/app.py, database/supabase_client.py, live_signal_monitor.py
   and database/bot_live_status.sql into the matching locations in your existing project.
   Back up the original files first.
2) Supabase > SQL Editor > New query: paste database/bot_live_status.sql and Run.
3) Keep your existing local .env on the Windows PC. Do NOT upload or share it.
   It must contain SUPABASE_URL and SUPABASE_SECRET_KEY (server-side key).
4) From project folder, install requirements if needed:
      pip install -r requirements.txt
5) Keep Octa MT5 Desktop logged into DEMO, then run:
      python live_signal_monitor.py
   It publishes H1/M5 status every 30 seconds. It sends NO orders.
6) In another terminal, test dashboard locally:
      python -m streamlit run dashboard/app.py --server.address 0.0.0.0
7) For access from anywhere, deploy dashboard/app.py to Streamlit Community Cloud
   using a private GitHub repository. Set secrets SUPABASE_URL and SUPABASE_SECRET_KEY
   in the app's hosting Secrets. Do not commit .env or the secret key.
   Dashboard hosting does not run MT5; the Windows PC must keep the monitor and MT5 open.

IMPORTANT:
- The dashboard is monitoring only. START/STOP order controls are intentionally omitted.
- Keep SUPABASE_SECRET_KEY private. For production, prefer a dedicated server-side
  write credential or Edge Function; never put the service-role key in browser code.
- This package does not create orders, modify SL/TP, or close trades.
