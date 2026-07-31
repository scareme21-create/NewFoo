"""Supabase JWT verification. Dev-friendly: if no JWT secret configured, auth is a no-op."""
from fastapi import Header, HTTPException
import jwt
from .settings import settings

async def current_user(authorization: str = Header(default="")):
    """Returns user_id (sub) if a valid Bearer token is present, else None (unless AUTH_REQUIRED)."""
    if not settings.SUPABASE_JWT_SECRET:
        return None  # dev mode: auth disabled
    token = authorization.replace("Bearer ", "").strip()
    if not token:
        if settings.AUTH_REQUIRED:
            raise HTTPException(status_code=401, detail="missing bearer token")
        return None
    try:
        payload = jwt.decode(token, settings.SUPABASE_JWT_SECRET,
                             algorithms=["HS256"], audience="authenticated")
        return payload.get("sub")
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"invalid token: {e}")
