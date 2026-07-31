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

class Plate(BaseModel):
    rank: int
    plate_type: str
    heroes: List[str]
    support_carb: Optional[str]
    plate_score: float
    why: str
    explain: Dict[str, Any]

class ThetaStamp(BaseModel):
    blend: float; income_band: str; income_conf: float; time_route: str
    effort_ceiling: float; adventurousness: float; rho_disc: float; spice_ceiling: int
    season: str; is_migrant: bool

class RecommendResponse(BaseModel):
    pull_id: str
    config_stamp: str
    theta: ThetaStamp
    plates: List[Plate]
    warnings: List[str] = []
