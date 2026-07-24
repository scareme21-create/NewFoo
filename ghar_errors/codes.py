"""Error-code register (Error Handling & Resilience Spec §5).

Codes make logs searchable and tie user-facing messages to server detail. Format
`<CATEGORY><NNN>`. The set is SMALL and CENTRAL — new codes are added HERE (a
governed edit), never invented ad hoc in a handler (spec §19). `is_registered()`
lets the exception base assert a code exists.
"""

# code -> human meaning. Behaviour lives on the exception classes (exceptions.py).
ERROR_CODES: dict[str, str] = {
    "CFG001": "required config key missing",          # startup abort
    "CFG002": "config failed validation",             # startup abort
    "VAL001": "missing/invalid request field",        # 400
    "RES001": "resource not found",                   # 404
    "REC001": "empty/thin candidate pool",            # 200 honest under-fill
    "REC002": "plate assembly failed",                # 500 (no partial return)
    "SAFE001": "safety subsystem unavailable",        # 503 refuse to serve
    "SAFE003": "per-dish safety eval failed",         # dish excluded, continue
    "DB001": "DB connection failed",                  # 503 (after retry)
    "DB004": "DB query timeout (transient)",          # retry then 503
    "DB021": "constraint violation",                  # 500, never retried
    "EXT001": "weather API timeout/error",            # degrade (proceed)
    "EXT002": "media/Cloudinary timeout",             # retry then degrade
    "SYS001": "unexpected internal error",            # 500 generic
    # Auth codes reserved, dormant until Supabase Auth ships (spec §2).
    "AUTH001": "authentication required or invalid",  # 401
    "AUTH003": "forbidden",                           # 403
}


def is_registered(code: str) -> bool:
    return code in ERROR_CODES


def meaning(code: str) -> str:
    return ERROR_CODES.get(code, "unknown code")
