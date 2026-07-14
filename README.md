# Ghar — backend (recommendation engine + API)

Extract this into `Ghar/Code/`. It contains everything the service needs:

```
Code/
  ghar_re/       the recommendation engine (do not edit — it's frozen)
  config/        the tunable settings (already set to the tuned v1.1 values)
  ghar_api/      the API service
  ghar_settings.txt  <- the ONE file you edit (a normal, visible text file)
```

Your database (810 dishes) already lives in Supabase — this connects to it.

--------------------------------------------------------------------
## The only thing you edit: ghar_settings.txt
--------------------------------------------------------------------
1. In the `Code/` folder, open the file **ghar_settings.txt** in any text
   editor (TextEdit, Notepad — anything). No renaming needed.
2. Find the line that starts with `SUPABASE_DB_URL=` and replace the value
   after the `=` with your real Supabase URL:
   - In Supabase: Project Settings -> Database -> Connection string ->
     **Session pooler** -> copy the whole URI.
   - Paste it right after the `=` (no quotes, no spaces).
3. Leave every other line exactly as it is. Save the file.

That's the whole configuration. No settings commands to type.

--------------------------------------------------------------------
## Easiest way to run it: Claude Code
--------------------------------------------------------------------
Open the `Ghar/Code` folder in Claude Code and paste this:

  "Install the requirements in ghar_api/requirements.txt, then run
   uvicorn ghar_api.app.main:app --port 8080, and tell me what
   http://localhost:8080/health returns."

It will handle the terminal work and report back.

--------------------------------------------------------------------
## Or run it yourself (copy-paste, from inside the Code folder)
--------------------------------------------------------------------
Mac:
  python3 -m venv .venv
  source .venv/bin/activate
  pip install -r ghar_api/requirements.txt
  uvicorn ghar_api.app.main:app --port 8080

Windows (PowerShell):
  python -m venv .venv
  .venv\Scripts\Activate.ps1
  pip install -r ghar_api/requirements.txt
  uvicorn ghar_api.app.main:app --port 8080

Then open this address in your browser:  http://localhost:8080/health

--------------------------------------------------------------------
## How you know it worked
--------------------------------------------------------------------
The health page should show:
  {"ok": true, "dishes": 810, "config_stamp": "... Config 1.1/1.1"}

- 810 = it read every dish from your live Supabase.
- 1.1/1.1 = the tuned settings are active.

If "dishes" is 0 or you see a connection error, the SUPABASE_DB_URL in .env is wrong —
re-copy it from the Session pooler in Supabase.

--------------------------------------------------------------------
## What's built now / what's next
--------------------------------------------------------------------
Built: /health and /v1/recommend (returns 7 ranked plates, each with a reason).
Next:  onboarding, feedback, and modes — these need the migration files to be added.
