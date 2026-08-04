"""D1-D7 household-intelligence derivations -> theta (the profile the spine reads).
v1: all confidence pinned 1.0; D7 latent inactive."""
import math
from dataclasses import dataclass, field
from . import reference as R
from .filters import session_diet_scope_allowed

# RFC-CADENCE-001 §3.1: label -> scalar c in [0,1] (higher = eats non-veg more often).
_CADENCE_SCALAR = {"rare_weekend":0.0, "weekend_frequent":0.5, "frequent_daily":1.0}

def _cadence_lookup(state, kb):
    """(label, scalar) for a state's non-veg cadence from the KB community_diet_default.
    Fallback (RFC-CADENCE-001 §3.1): unknown state -> neutral, never error."""
    for cat in kb["community_diet_default"].values():
        if state in cat["states"]:
            label = cat["default_cadence"]
            return label, _CADENCE_SCALAR[label]
    return "unknown", 0.5

def _sig(x): return 1/(1+math.exp(-x))
def _age_band(age):
    if age<=24: return "<=24"
    if age<=34: return "25-34"
    if age<=50: return "35-50"
    if age<=64: return "51-64"
    return "65+"

@dataclass
class Theta:
    # identity
    home_state:str; current_state:str; local_palette:str; region_zone:str; blend:float
    # constraints (hard)
    diet:str; meat_exclusions:tuple; is_jain:bool; is_vegan:bool; allergens:frozenset   # is_vegan: RFC-ONBOARD-001 flag layered on diet='veg' (like is_jain), not a new diet enum value
    weaning_present:bool; spice_ceiling:int; texture_floor:str; heaviness_ceiling:int
    # derived controls
    income_band:str; income_conf:float; time_route:str; effort_ceiling:float
    adventurousness:float; rho_disc:float; variety_pressure:float; batch_posture:int
    non_veg_cadence:float   # D6, RFC-CADENCE-001: home/local-blended soft scalar in [0,1]
    # context (today)
    slot:str; season:str; weather:str; active_modes:tuple; calorie_target:float
    objective:str; is_weekend:bool
    selected_cuisine_groups:frozenset = field(default_factory=frozenset)  # RFC-CUISINE-001: request-scoped, never persisted
    session_diet_scope:str = "ALL"   # RFC-DIETFILTER-001: request-scoped meal-type narrowing, never persisted
    meta:dict = field(default_factory=dict)

def derive_theta(ans, ctx, cfg):
    """ans = onboarding answers dict (Q1..Q15 + allergens etc); ctx = today's context."""
    P=cfg["derivation_params"]
    # ---- context expansion ----
    zone_home = R.zone_of_state(ans["home_state"]) or "North"
    zone_local= R.zone_of_state(ans["current_state"]) or zone_home
    is_migrant = zone_home != zone_local
    ages = ans.get("ages",[ans.get("age",35)])
    age_primary = max(set(ages), key=ages.count) if ages else 35
    ab = _age_band(age_primary)

    # ---- D1 income proxy ----
    d1=P["D1_income"]; w=d1["weights"]
    earners_n = min(max(ans.get("earners",1)/2,0),1)
    hh_size = max(ans.get("household_size",len(ages) or 1),1)
    dependents = max(hh_size - ans.get("earners",1),0)
    depend_ratio = dependents/hh_size
    city_tier_n = d1["city_tier_n"].get(ans.get("city_tier","tier2"),0.6)
    cook_hired = 1 if ans.get("who_cooks")=="hired_cook" else 0
    eatout_n = min(ans.get("eat_out_per_week",1)/d1["eatout_divisor"],1)
    age_factor = d1["age_factor"].get(ab,0.85)
    s_income=_sig(w["a0"]+w["a_earn"]*earners_n+w["a_dep"]*(1-depend_ratio)+w["a_city"]*city_tier_n
                  +w["a_cook"]*cook_hired+w["a_eat"]*eatout_n+w["a_age"]*age_factor)
    sub=[earners_n,(1-depend_ratio),city_tier_n,cook_hired,eatout_n]
    mean=sum(sub)/len(sub); std=(sum((x-mean)**2 for x in sub)/len(sub))**0.5
    income_conf=1-min(max(2*std,0),1)
    if income_conf < d1["conf_lo"]: s_income = 0.45   # conservative when unsure
    income_band = "low" if s_income<d1["band_cuts"]["low_below"] else ("high" if s_income>=d1["band_cuts"]["high_at_or_above"] else "mid")

    # ---- D4 blend ----
    d4=P["D4_blend"]; w4=d4["weights"]
    elders = 1 if any(a>=65 for a in ages) else 0
    tenure_n = d4["tenure_n_default"]
    if not is_migrant: blend=1.0
    else: blend=min(max(w4["c0"]+w4["c_elder"]*elders+w4["c_age"]*age_factor-w4["c_tenure"]*tenure_n, w4["blend_min"]),1.0)
    local_palette = ans.get("current_city") or ans["current_state"]

    # ---- D6 non_veg_cadence (RFC-CADENCE-001): home/local-blended via the D4 base blend ----
    kb = cfg["knowledge_base"]
    cadence_label_home, c_home = _cadence_lookup(ans["home_state"], kb)
    cadence_label_local, c_local = _cadence_lookup(ans["current_state"], kb)
    non_veg_cadence = blend*c_home + (1-blend)*c_local

    # ---- D5 household ----
    d5=P["D5_household"]; hh=ans.get("household_type","couple")
    st=d5["spice_tol"]
    spice_ceiling=min(st.get(_band_for(a),4) for a in ages) if ages else 4
    texture_floor = "soft" if (ans.get("weaning_present") or any(a>=65 for a in ages)) else "none"
    heaviness_ceiling = d5["heaviness_ceiling_senior"] if any(a>=65 for a in ages) else 3
    variety_pressure = d5["variety_pressure"].get(hh,0.5)
    batch_posture = 1 if hh in ("joint","couple_kids_parents") else 0

    # ---- D2 time route (needs D1) ----
    is_weekend = bool(ctx.get("weekend", False))
    d2=P["D2_time_route"]; ec=d2["effort_ceiling"]
    who=ans.get("who_cooks","family")
    if who=="hired_cook": effort_ceiling=ec["hired_cook"]*d2["avail_discount"];
    elif who=="order_tiffin": effort_ceiling=ec["order_tiffin"]
    elif who=="self": effort_ceiling=ec["self_weekend"] if is_weekend else ec["self_weekday"]
    else: effort_ceiling=ec["family"]
    time_pressure=min(max(0.5*earners_n+0.3*(who=="self")-0.2*eatout_n,0),1)
    if who=="hired_cook": time_route="DELEGATE"
    elif time_pressure>0.5 and income_band=="high": time_route="OUTSOURCE"
    else: time_route="SIMPLIFY"

    # ---- D3 adventurousness (needs D1,D4) ----
    d3=P["D3_adventurousness"]; w3=d3["weights"]
    age_nov=d3["age_novelty"].get(ab,0.5); hh_nov=d3["hh_novelty"].get(hh,0.5)
    A=min(max(w3["b0"]+w3["b_age"]*age_nov+w3["b_hh"]*hh_nov+w3["b_inc"]*s_income
              +w3["b_migr"]*(1-blend)+w3["b_eat"]*eatout_n,0),1)
    rho_disc=d3["rho_floor"]+A*d3["rho_span_v1"]

    # ---- RFC-ONBOARD-001: diet stays a 3-value engine enum; Jain/Vegan are flags layered on veg.
    #      diet=Jain  -> veg + is_jain ;  diet=Vegan -> veg + is_vegan. Old-shape inputs (veg + flags) pass through unchanged.
    diet_in  = ans.get("diet","veg")
    is_jain  = bool(ans.get("is_jain",False))
    is_vegan = bool(ans.get("is_vegan",False))
    if diet_in == "jain":  diet_in, is_jain  = "veg", True
    if diet_in == "vegan": diet_in, is_vegan = "veg", True

    # ---- RFC-DIETFILTER-001: session meal-type filter — tighten-only, validated against the
    #      diet ceiling here (not trusted from the client). An out-of-range request falls back
    #      to ALL for this pull and is flagged in meta for the caller to log, never a hard error.
    requested_scope = (ctx.get("session_diet_scope") or "ALL").upper()
    scope_rejected = not session_diet_scope_allowed(diet_in, requested_scope)
    session_diet_scope = "ALL" if scope_rejected else requested_scope

    # ---- RFC-DERIV-001: D4 blend_slot (spec line 140) — m_palette reads the SLOT-adjusted
    #      blend, not the base one; D3 above already used the base `blend` as spec requires.
    so = d4["slot_offsets"]; slot = ctx["slot"]
    if slot == "breakfast": blend_slot = max(blend, so["breakfast_min"])
    elif slot == "lunch":   blend_slot = min(max(blend + so["lunch_delta"], 0.0), 1.0)
    else:                   blend_slot = min(max(blend + so["dinner_delta"], 0.0), 1.0)  # dinner (+ any other slot)

    return Theta(
        home_state=ans["home_state"], current_state=ans["current_state"], local_palette=local_palette,
        region_zone=zone_local, blend=round(blend_slot,4),
        diet=diet_in, meat_exclusions=tuple(ans.get("meat_exclusions",[])),
        is_jain=is_jain, is_vegan=is_vegan, allergens=frozenset(ans.get("allergens",[])),
        weaning_present=bool(ans.get("weaning_present",False)), spice_ceiling=spice_ceiling,
        texture_floor=texture_floor, heaviness_ceiling=heaviness_ceiling,
        income_band=income_band, income_conf=round(income_conf,3), time_route=time_route,
        effort_ceiling=round(effort_ceiling,3), adventurousness=round(A,3), rho_disc=round(rho_disc,4),
        variety_pressure=variety_pressure, batch_posture=batch_posture,
        non_veg_cadence=round(non_veg_cadence,4),
        slot=ctx["slot"], season=ctx.get("season") or R.season_of_month(ctx.get("month",7)),
        weather=ctx.get("weather","none"), active_modes=tuple(ctx.get("modes",[])),
        calorie_target=ctx.get("calorie_target"), objective=ans.get("objective","awesome_taste"),
        is_weekend=is_weekend,
        selected_cuisine_groups=frozenset(ctx.get("cuisine_groups") or []),
        session_diet_scope=session_diet_scope,
        meta={"income_s":round(s_income,3),"age_band":ab,"is_migrant":is_migrant,"time_pressure":round(time_pressure,3),
              "blend_base":round(blend,4),"cadence_home":cadence_label_home,"cadence_local":cadence_label_local,
              "session_diet_scope_rejected":scope_rejected,"session_diet_scope_requested":requested_scope})

def _band_for(age):
    if age<2: return "weaning"
    if age<=4: return "toddler"
    if age<=12: return "child"
    if age<=19: return "teen"
    if age<65: return "adult"
    return "senior"
