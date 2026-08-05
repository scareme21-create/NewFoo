"""Vercel entrypoint: re-exports the existing FastAPI app for the @vercel/python
ASGI builder. No app logic lives here -- ghar_api/app/main.py stays the single
source of truth; this file only exists because Vercel expects api/index.py."""
from ghar_api.app.main import app  # noqa: F401
