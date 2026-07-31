"""Ghar RE API — recommend + explain slice.
Loads + freezes the engine catalogue/config once at startup; serves in-memory (~8ms)."""
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from ghar_re import load_config, load_catalogue, recommend   # the frozen engine, unchanged
from .settings import settings
from .state import state
from .auth import current_user
from .models import RecommendRequest, RecommendResponse, Plate, ThetaStamp

@asynccontextmanager
async def lifespan(app: FastAPI):
    # LOAD -> FREEZE (runtime contract). Catalogue from Supabase; config from disk.
    import os; os.environ["GHAR_CONFIG_DIR"] = settings.GHAR_CONFIG_DIR
    state.config = load_config(settings.GHAR_CONFIG_DIR)
    dsn = {"dsn": settings.SUPABASE_DB_URL} if settings.SUPABASE_DB_URL else None
    state.catalogue = load_catalogue(dsn) if dsn else load_catalogue()
    v = dict(state.config["_stamp"])
    state.config_stamp = f"Spine v1.0 · KB v0.2 · Config {v.get('base_weights')}/{v.get('pairing_rules')}"
    yield
    state.catalogue = None; state.config = None

app = FastAPI(title="Ghar RE API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.get("/health")
async def health():
    ok = state.catalogue is not None and state.config is not None
    return {"ok": ok, "dishes": len(state.catalogue) if ok else 0, "config_stamp": state.config_stamp}

@app.post("/v1/recommend", response_model=RecommendResponse)
async def recommend_endpoint(req: RecommendRequest, uid: str | None = Depends(current_user)):
    if state.catalogue is None:
        raise HTTPException(503, "catalogue not loaded")
    ans = req.profile
    if ans is None:
        # persistence slice will load stored onboarding answers by user_id here
        raise HTTPException(422, "profile required (user_id lookup lands with the onboarding slice)")
    ctx = req.context.model_dump()
    th, plates, stats = recommend(state.catalogue, ans, ctx, state.config, k=req.k)
    pull_id = str(uuid.uuid4())
    # TODO(persistence slice): batched write recommendation_pull + recommendation_plate (breakdown sampled)
    out_plates = [Plate(
        rank=p["rank"], plate_type=p["plate_type"], heroes=p["heroes"],
        support_carb=p["support_carb"], plate_score=p["plate_score"],
        why=p["why"], explain=_explain_of(p),
    ) for p in plates]
    return RecommendResponse(
        pull_id=pull_id, config_stamp=state.config_stamp,
        theta=ThetaStamp(
            blend=th.blend, income_band=th.income_band, income_conf=th.income_conf,
            time_route=th.time_route, effort_ceiling=th.effort_ceiling,
            adventurousness=th.adventurousness, rho_disc=th.rho_disc,
            spice_ceiling=th.spice_ceiling, season=th.season,
            is_migrant=bool(th.meta.get("is_migrant")),
        ),
        plates=out_plates, warnings=stats.get("warnings", []),
    )

def _explain_of(p):
    """Flatten the engine's per-plate breakdown into the explain payload."""
    b = p.get("breakdown", {})
    if p["plate_type"] == "pair":
        dry = b.get("dry", {}); liq = b.get("liquid", {})
        return {"compat": b.get("compat"),
                "dry":    {"base": dry.get("base"), "gain": dry.get("gain"), "modules": dry.get("modules")},
                "liquid": {"base": liq.get("base"), "gain": liq.get("gain"), "modules": liq.get("modules")}}
    hero = b.get("hero", {})
    return {"base": hero.get("base"), "gain": hero.get("gain"), "modules": hero.get("modules")}
