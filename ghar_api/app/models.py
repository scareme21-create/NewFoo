"""Request/response contracts for /v1/recommend + /v1/explain."""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

class Context(BaseModel):
    slot: str = Field(..., description="breakfast|lunch|dinner")
    date: Optional[str] = None                 # ISO date; server derives season/weekday
    month: Optional[int] = None                # fallback if date not given
    weekend: Optional[bool] = None
    weather: Optional[str] = "none"            # none|rain|hot|cold (from client weather API on Q4 loc)
    modes: List[str] = []                      # e.g. ["fasting"], ["veg_today"]
    calorie_target: Optional[float] = None

class RecommendRequest(BaseModel):
    # Until onboarding persistence lands, callers pass the profile inline.
    # Once persisted, an authenticated user_id lets the server load stored theta instead.
    profile: Optional[Dict[str, Any]] = None   # Q1..Q15 answers dict
    user_id: Optional[str] = None
    context: Context
    k: int = 7
    # RFC-CUISINE-001: request-time soft cuisine preference (session-scoped, never persisted
    # to the profile). Unknown/invalid group values are silently inert, not a 400 (soft signal
    # fails open) -- validated only as a list of strings at this boundary.
    cuisine_groups: Optional[List[str]] = None
    # RFC-DIETFILTER-001: "Session Meal-Type Filter" -- session-scoped, tighten-only narrowing of
    # the onboarding diet ceiling (ALL|VEG|EGG|NON_VEG), never persisted. Always sent (default
    # ALL) by the client; a value outside the caller's diet ceiling is rejected server-side and
    # silently falls back to ALL for this pull (never a 400 -- see engine.py's warnings).
    session_diet_scope: str = "ALL"
    # RFC-CALIB-001: "recommend" (default) = normal assemble-7; "calibration" = the cold-start
    # grid (single heroes, cell_role assigned). Same surface, per calibration_matrix_spec_v1 §5.
    mode: str = "recommend"

class Plate(BaseModel):
    rank: int
    plate_type: str
    heroes: List[str]
    hero_dish_ids: List[Optional[str]] = []   # parallel to heroes; catalogue dish ids (None if unmapped)
    support_carb: Optional[str]
    support_carb_dish_id: Optional[str] = None
    total_mins: Optional[int] = None          # primary hero's prep time (minutes)
    calories: Optional[int] = None            # primary hero's calories
    difficulty: Optional[str] = None          # Easy | Medium | Hard
    tags: List[str] = []                      # display hashtags (cuisine / category / diet)
    image_public_id: Optional[str] = None     # primary hero's Cloudinary public_id (None if unseeded)
    plate_score: float
    why: str
    explain: Dict[str, Any]
    # RFC-CALIB-001: set only in calibration mode ("expected_positive" | "planted_negative").
    # Present as data for the client to echo back on /v1/feedback -- never rendered to the user.
    cell_role: Optional[str] = None

class ThetaStamp(BaseModel):
    blend: float; income_band: str; income_conf: float; time_route: str
    effort_ceiling: float; adventurousness: float; rho_disc: float; spice_ceiling: int
    season: str; is_migrant: bool
    diet: str  # RFC-DIETFILTER-001: lets the client gate the meal-type filter UI (hidden for veg)

class RecommendResponse(BaseModel):
    pull_id: str
    config_stamp: str
    theta: ThetaStamp
    plates: List[Plate]
    warnings: List[str] = []

class OnboardingRequest(BaseModel):
    user_id: Optional[str] = None          # Supabase auth uid; if absent (dev) one is generated
    profile: Dict[str, Any]                # Q1..Q15 answers (+ allergens as slugs)
    # RFC-CALIB-001 §6: stamps user_profile.calibration_completed_at (an engagement marker, not
    # a tap-count gate) -- set when the user finishes OR skips the Final Dish calibration screen.
    calibration_completed: bool = False

class OnboardingResponse(BaseModel):
    app_user_id: str
    theta: ThetaStamp
    stored: bool = True

class FeedbackRequest(BaseModel):
    user_id: str
    event_source: str                      # calibration | selection | adhoc_filter | cooked
    dish_id: Optional[str] = None
    source_plate_id: Optional[str] = None
    slot: Optional[str] = None
    plan_date: Optional[str] = None
    strength: Optional[str] = None         # soft | hard | seed | contextual
    payload: Optional[Dict[str, Any]] = None
    # optional: promote a chosen plate into the meal plan
    select: Optional[Dict[str, Any]] = None   # {plate_type, hero_dish_id, pair_dish_id, support_carb_dish_id, state}

class FeedbackResponse(BaseModel):
    signal_id: str
    meal_plan_entry_id: Optional[str] = None

class AnalyticsRequest(BaseModel):
    # Raw UX telemetry (analytics_event) — engine-INERT in v1, collected for v2. Kept apart
    # from signal_event (the trusted family). v1 uses event_type='like' (dislike stays dormant).
    user_id: str
    event_type: str                        # like | dislike | swipe | dwell | ... (v1: like)
    screen: Optional[str] = None
    dish_id: Optional[str] = None
    properties: Optional[Dict[str, Any]] = None
    session_id: Optional[str] = None

class AnalyticsResponse(BaseModel):
    event_id: str

class SetDisplayNameRequest(BaseModel):
    # Denormalizes the Supabase Auth display name into app_user.display_name (set at
    # create-id, before the onboarding profile exists) -- account-level, not part of θ.
    user_id: Optional[str] = None
    display_name: str

class SetDisplayNameResponse(BaseModel):
    app_user_id: str
    display_name: str

class CuisineGroup(BaseModel):
    slug: str
    display_name: str

class CuisinesResponse(BaseModel):
    groups: List[CuisineGroup]
