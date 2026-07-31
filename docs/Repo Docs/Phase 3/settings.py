"""Env-driven settings. Nothing secret is committed; all read from environment."""
import os
class Settings:
    # Supabase Postgres — session pooler connection string (postgresql://...)
    SUPABASE_DB_URL   = os.environ.get("SUPABASE_DB_URL", "")
    # Supabase Auth JWT secret (Project Settings -> API -> JWT secret). If empty, auth is disabled (dev).
    SUPABASE_JWT_SECRET = os.environ.get("SUPABASE_JWT_SECRET", "")
    AUTH_REQUIRED     = os.environ.get("AUTH_REQUIRED", "false").lower() == "true"
    # where the frozen config YAMLs live (base_weights.yaml etc.)
    GHAR_CONFIG_DIR   = os.environ.get("GHAR_CONFIG_DIR", "/mnt/project")
    # persist full score breakdowns for ~this fraction of pulls (engine note: breakdown sampling)
    BREAKDOWN_SAMPLE_RATE = float(os.environ.get("BREAKDOWN_SAMPLE_RATE", "0.1"))
settings = Settings()
