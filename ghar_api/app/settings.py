"""Env-driven settings. Reads a visible 'ghar_settings.txt' (or .env) so no typed env vars are needed."""
import os
try:
    from dotenv import load_dotenv
    load_dotenv("ghar_settings.txt")   # visible file, non-coder friendly (takes precedence)
    load_dotenv()                       # also honor a .env if someone prefers it
except Exception:
    pass

class Settings:
    # Single dev-vs-prod switch (Resilience spec §11): 'local' returns verbose error
    # detail (message+detail+trace); 'prod' returns safe, generic messages only.
    # Defaults to 'local' (this build runs locally); production MUST set GHAR_ENV=prod.
    GHAR_ENV          = os.environ.get("GHAR_ENV", "local").lower()
    SUPABASE_DB_URL   = os.environ.get("SUPABASE_DB_URL", "")
    SUPABASE_JWT_SECRET = os.environ.get("SUPABASE_JWT_SECRET", "")
    AUTH_REQUIRED     = os.environ.get("AUTH_REQUIRED", "false").lower() == "true"
    GHAR_CONFIG_DIR   = os.environ.get("GHAR_CONFIG_DIR", "./config")
    BREAKDOWN_SAMPLE_RATE = float(os.environ.get("BREAKDOWN_SAMPLE_RATE", "0.1"))
settings = Settings()
