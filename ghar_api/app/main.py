"""Ghar RE API — recommend + explain + onboarding + feedback + modes.
Loads + freezes engine catalogue/config at startup; serves in-memory; persists to Supabase."""
import os, uuid, time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

_IST = ZoneInfo("Asia/Kolkata")

from ghar_re import load_config, load_catalogue, recommend
from ghar_logging import get_logger, init_logging, shutdown_logging
from ghar_logging.middleware import RequestLoggingMiddleware
from ghar_errors import GharError, GharConfigError, SafetyUnavailableError
from .error_handlers import install_error_handlers
from .settings import settings
from .state import state
from .auth import current_user
from . import db
from .models import (RecommendRequest, RecommendResponse, Plate, ThetaStamp,
                     OnboardingRequest, OnboardingResponse, FeedbackRequest, FeedbackResponse,
                     AnalyticsRequest, AnalyticsResponse)
from ghar_re import profile as prof
from .onboarding import normalize_onboarding

log = get_logger(__name__)               # -> ghar.api
rec_log = get_logger("ghar.recommendation")  # §10 RECOMMENDATION events, logged at the boundary
health_log = get_logger("ghar.health")

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_logging()  # first, so the rest of startup is logged
    log.info("API starting: loading config + catalogue", extra={"category": "SYSTEM"})
    os.environ["GHAR_CONFIG_DIR"] = settings.GHAR_CONFIG_DIR

    # Startup fails hard; runtime contains (Resilience spec §10). Bad config, an empty
    # catalogue, or an empty allergen safety-reference must abort boot loudly — never
    # be discovered mid-recommendation.
    try:
        state.config = load_config(settings.GHAR_CONFIG_DIR)
    except GharError:
        raise
    except Exception as e:
        log.exception("config load failed", extra={"category": "SYSTEM"})
        raise GharConfigError("configuration failed to load", code="CFG002", detail=str(e))
    if not state.config:
        raise GharConfigError("configuration is empty", code="CFG001")

    dsn = {"dsn": settings.SUPABASE_DB_URL} if settings.SUPABASE_DB_URL else None
    state.catalogue = load_catalogue(dsn) if dsn else load_catalogue()
    if not state.catalogue:
        raise GharConfigError("dish catalogue is empty at startup", code="CFG002")
    state.dishes_by_name = {d.name: d for d in state.catalogue.values()}  # for Plate metadata lookup
    v = dict(state.config["_stamp"])
    cfgver = v.get("base_weights")
    state.versions = {"spine": "v1.0", "kb": "v0.2", "config": str(cfgver)}
    state.release_id = os.environ.get("RELEASE_ID", f"v1-{cfgver}")
    state.config_stamp = f"Spine v1.0 · KB v0.2 · Config {v.get('base_weights')}/{v.get('pairing_rules')}"
    if settings.SUPABASE_DB_URL:
        db.init_pool(); db.load_reference(state.catalogue)
        # Safety-reference presence check: without the allergen slug->id map we cannot
        # guarantee any dish is safe -> refuse to boot (§1 corner case, §10).
        if not db.REF.get("allergen"):
            raise SafetyUnavailableError("allergen safety-reference empty at startup", code="SAFE001")
        db.ensure_release(state.release_id, "v1.0", "v0.2", str(cfgver))
    log.info(f"API ready: {len(state.catalogue)} dishes loaded | {state.config_stamp}", extra={"category": "SYSTEM"})
    yield
    log.info("API shutting down", extra={"category": "SYSTEM"})
    state.catalogue = None; state.config = None
    shutdown_logging()

app = FastAPI(title="Ghar RE API", version="0.2.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.add_middleware(RequestLoggingMiddleware)  # outermost app middleware: times every request
install_error_handlers(app)                   # central type -> response mapping (§11)

def _theta_stamp(th):
    return ThetaStamp(blend=th.blend, income_band=th.income_band, income_conf=th.income_conf,
        time_route=th.time_route, effort_ceiling=th.effort_ceiling, adventurousness=th.adventurousness,
        rho_disc=th.rho_disc, spice_ceiling=th.spice_ceiling, season=th.season,
        is_migrant=bool(th.meta.get("is_migrant")))

def _resolve_allergens(ans):
    if ans.get("allergens"):
        ans = {**ans, "allergens": db.resolve_allergen_ids(ans["allergens"])}
    return ans

@app.get("/health")
async def health():
    """§12 health: fail-closed. DB configured but unreachable (or engine not
    loaded) -> 'down' + HTTP 503. No DB configured (dev, inline-profile mode)
    -> 'degraded' + 200."""
    reachable, counts = db.health_counts()
    loaded = state.catalogue is not None and state.config is not None
    versions = getattr(state, "versions", {}) or {}
    if not loaded or (settings.SUPABASE_DB_URL and not reachable):
        status = "down"
    elif not settings.SUPABASE_DB_URL:
        status = "degraded"
    else:
        status = "ok"
    payload = {
        "status": status,
        "timestamp": datetime.now(_IST).strftime("%Y-%m-%d %H:%M:%S IST"),
        "database": {"reachable": reachable, **counts},
        "config_version": versions.get("config"),
        "kb_version": versions.get("kb"),
        "catalogue_version": "v1_LOCKED",
        "release_id": getattr(state, "release_id", None),
    }
    if status == "ok":
        health_log.debug("health ok", extra={"category": "HEALTH"})
    else:
        health_log.warning(f"health {status} (db_reachable={reachable}, loaded={loaded})", extra={"category": "HEALTH"})
    return JSONResponse(payload, status_code=503 if status == "down" else 200)

@app.get("/v1/modes")
async def modes():
    return {"modes": [
        {"key": "fasting", "label": "Fasting (vrat/farali)", "type": "filter"},
        {"key": "veg_today", "label": "Vegetarian today", "type": "filter"},
        {"key": "festival", "label": "Festival plate", "type": "boost"},
        {"key": "weather", "label": "Weather-aware (auto from location)", "type": "boost"},
    ]}

@app.post("/v1/onboarding", response_model=OnboardingResponse)
async def onboarding(req: OnboardingRequest, uid: str | None = Depends(current_user)):
    app_user_id = uid or req.user_id or str(uuid.uuid4())
    ans, extras = normalize_onboarding(dict(req.profile))  # RFC-ONBOARD-001: 5-screen -> engine shape
    ans = _resolve_allergens(ans)
    now = datetime.now(timezone.utc)
    ctx = {"slot": "dinner", "month": now.month}          # neutral ctx; dynamic fields recomputed at recommend
    th = prof.derive_theta(ans, ctx, state.config)
    if settings.SUPABASE_DB_URL:
        db.upsert_user_and_profile(app_user_id, ans, th, ans.get("allergens", []), extras)
    return OnboardingResponse(app_user_id=app_user_id, theta=_theta_stamp(th), stored=bool(settings.SUPABASE_DB_URL))

@app.post("/v1/recommend", response_model=RecommendResponse)
async def recommend_endpoint(req: RecommendRequest, uid: str | None = Depends(current_user)):
    if state.catalogue is None:
        raise HTTPException(503, "catalogue not loaded")
    app_user_id = uid or req.user_id
    if req.profile is not None:
        ans, _ = normalize_onboarding(dict(req.profile))   # accept 5-screen shape here too; identity for old-shape
        ans = _resolve_allergens(ans)
    elif app_user_id and settings.SUPABASE_DB_URL:
        ans = db.load_onboarding(app_user_id)
        if ans is None:
            raise HTTPException(404, "no stored profile for this user_id; run onboarding first")
    else:
        raise HTTPException(422, "provide profile (dev) or user_id with a stored profile")
    ctx = req.context.model_dump()
    rec_log.info(f"start | user={app_user_id or '-'} household={ans.get('household_type', '-')} "
                 f"slot={ctx.get('slot')} modes={ctx.get('modes', [])}", extra={"category": "RECOMMENDATION"})
    t0 = time.perf_counter()
    th, plates, stats = recommend(state.catalogue, ans, ctx, state.config, k=req.k)
    gen_ms = int((time.perf_counter() - t0) * 1000)
    # NOTE: stats.filtered_out is a TOTAL; per-filter (diet/allergen/jain) counts would
    # need an additive change inside frozen ghar_re/engine.py -> deferred to an RFC.
    top_score = plates[0]["plate_score"] if plates else None
    rec_log.info(f"complete | eligible={stats.get('eligible')} filtered_out={stats.get('filtered_out')} "
                 f"candidates={stats.get('candidate_plates')} plates={len(plates)} top_score={top_score} "
                 f"| {state.config_stamp}", extra={"category": "RECOMMENDATION", "duration_ms": gen_ms})

    warnings = list(stats.get("warnings", []))
    pull_id = str(uuid.uuid4())
    if app_user_id and settings.SUPABASE_DB_URL:
        try:
            pull_id = db.log_pull_and_plates(app_user_id, th, ctx, plates, gen_ms,
                        stats.get("candidate_plates", 0), state.release_id, state.versions)
        except Exception as e:
            warnings.append(f"logging skipped: {e}")

    out = [_plate_of(p) for p in plates]
    return RecommendResponse(pull_id=pull_id, config_stamp=state.config_stamp,
                             theta=_theta_stamp(th), plates=out, warnings=warnings)

@app.post("/v1/feedback", response_model=FeedbackResponse)
async def feedback(req: FeedbackRequest, uid: str | None = Depends(current_user)):
    if not settings.SUPABASE_DB_URL:
        raise HTTPException(503, "feedback requires a database connection")
    app_user_id = uid or req.user_id
    slot_id = db.REF["meal_slot"].get(req.slot) if req.slot else None
    occurred = datetime.now(timezone.utc)
    sig = db.log_signal(app_user_id, req.event_source, occurred, dish_id=req.dish_id,
                        source_plate_id=req.source_plate_id, meal_slot_id=slot_id,
                        plan_date=req.plan_date, strength=req.strength, payload=req.payload)
    mpe_id = None
    if req.select:
        s = req.select
        mpe_id = db.upsert_meal_plan_entry(app_user_id, req.plan_date, req.slot,
                    s.get("plate_type"), s.get("hero_dish_id"), s.get("pair_dish_id"),
                    s.get("support_carb_dish_id"), s.get("state", "selected"), req.source_plate_id)
    return FeedbackResponse(signal_id=sig, meal_plan_entry_id=mpe_id)

@app.post("/v1/analytics", response_model=AnalyticsResponse)
async def analytics(req: AnalyticsRequest, uid: str | None = Depends(current_user)):
    # Raw UX telemetry (analytics_event) — engine-inert in v1, kept apart from signal_event.
    if not settings.SUPABASE_DB_URL:
        raise HTTPException(503, "analytics requires a database connection")
    app_user_id = uid or req.user_id
    occurred = datetime.now(timezone.utc)
    eid = db.log_analytics_event(app_user_id, req.event_type, occurred, screen=req.screen,
                                 dish_id=req.dish_id, properties=req.properties, session_id=req.session_id)
    return AnalyticsResponse(event_id=eid)

def _tags_of(d):
    """Display hashtags from a dish's cuisine / category / diet (snake_case → Title Case)."""
    raw = []
    if getattr(d, "cuisine_group", None): raw.append(d.cuisine_group)
    for c in (getattr(d, "dish_category", "") or "").split(","):
        if c.strip(): raw.append(c.strip())
    if getattr(d, "diet", None): raw.append(d.diet)
    return [t.replace("_", " ").title() for t in raw][:4]

def _plate_of(p):
    """Build the Plate response: engine names + score/why, plus catalogue dish ids (for
    /v1/feedback) and the primary hero's display metadata (time/calories/difficulty/tags)."""
    heroes = p["heroes"]
    hero = state.dishes_by_name.get(heroes[0]) if heroes else None
    carb = p.get("support_carb")
    return Plate(
        rank=p["rank"], plate_type=p["plate_type"], heroes=heroes,
        hero_dish_ids=[db.REF["dish_name_to_id"].get(n) for n in heroes],
        support_carb=carb,
        support_carb_dish_id=(db.REF["carb_name_to_id"].get(carb) if carb else None),
        total_mins=(hero.total_mins if hero else None),
        calories=(hero.calories if hero else None),
        difficulty=(hero.difficulty.title() if hero and hero.difficulty else None),
        tags=(_tags_of(hero) if hero else []),
        image_public_id=(db.REF["dish_image"].get(str(hero.id)) if hero else None),
        plate_score=p["plate_score"], why=p["why"], explain=_explain_of(p),
    )

def _explain_of(p):
    b = p.get("breakdown", {})
    if p["plate_type"] == "pair":
        dry = b.get("dry", {}); liq = b.get("liquid", {})
        return {"compat": b.get("compat"),
                "dry":    {"base": dry.get("base"), "gain": dry.get("gain"), "modules": dry.get("modules")},
                "liquid": {"base": liq.get("base"), "gain": liq.get("gain"), "modules": liq.get("modules")}}
    hero = b.get("hero", {})
    return {"base": hero.get("base"), "gain": hero.get("gain"), "modules": hero.get("modules")}
