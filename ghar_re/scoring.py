"""BASE score (sum of rule modules) x GAIN_Q15. Returns score + per-module breakdown (explainability)."""
import re
from . import reference as R

# ---------- BASE modules: each (dish, theta) -> [0,1] (weather signed [-1,1]) ----------
def m_palette(dish, th, rho_disc):
    def cuis(state, group):
        if dish.state_origin and dish.state_origin==state: return 1.0
        if dish.parent_cuisine and group and dish.parent_cuisine==group: return 0.70
        z_dish=R.zone_of_group(dish.cuisine_group)
        z_state=R.zone_of_state(state)
        if z_dish and z_state and z_dish==z_state: return 0.40
        if z_dish and z_state and z_dish in R.ADJACENT.get(z_state,set()): return 0.15
        return 0.0
    home = cuis(th.home_state, None)
    z_local=th.region_zone
    # local palette contribution via zone match
    z_dish=R.zone_of_group(dish.cuisine_group)
    local = 1.0 if (dish.state_origin and R.zone_of_state(dish.state_origin)==z_local) else \
            (0.4 if z_dish==z_local else (0.15 if z_dish in R.ADJACENT.get(z_local,set()) else 0.0))
    val = th.blend*home + (1-th.blend)*local
    if dish.scope_tier=="experimental": val *= rho_disc
    return max(0.0,min(1.0,val))

def m_slot(dish, th):
    return 1.0 if th.slot in dish.meal_slots else 0.0

def m_season(dish, th):
    we=set(dish.weather_affinity)
    if th.season=="summer":
        if we & R.WE_COOL: return 1.0
        if "cold" in we: return 0.0
        return 0.5
    if th.season=="winter":
        if "cold_weather" in we: return 1.0
        if we & R.WE_COOL: return 0.0
        return 0.5
    if th.season=="monsoon":
        if "rainy" in we: return 1.0
        return 0.5
    return 0.5

def m_age(dish, th, p_spice=0.3, p_tex=0.5):
    pen=0.0
    if (dish.spice or 0) > th.spice_ceiling: pen += p_spice*((dish.spice-th.spice_ceiling))
    if th.texture_floor=="soft" and (dish.heaviness or 0) > th.heaviness_ceiling: pen += p_tex
    return max(0.0,1.0-min(pen,1.0))

def m_household(dish, th):
    v=0.5
    if th.batch_posture and dish.hero_role in ("liquid","single","standalone"): v=0.7
    if th.variety_pressure>0.7 and dish.hero_role in ("dry","liquid"): v=max(v,0.6)
    return v

def m_cadence(dish, th, k_weekend):
    """D6 non_veg_cadence (RFC-CADENCE-001): soft, demotion-only nudge — never a filter.
    Veg/egg dishes are untouched; non-veg gets demoted more on weekdays than weekends,
    scaled by how rarely the household's home/local region eats non-veg."""
    if dish.diet != "non_veg": return 0.0
    c = th.non_veg_cadence
    if th.is_weekend: return -(1-c)*k_weekend
    return -(1-c)

def _tok(s):
    return frozenset(re.split(r"[-_]", s))

def m_prior(dish, th, region_slot_prior):
    """B8: PRIOR[zone][slot](x) — authored region x slot boosts (config/knowledge_base.yaml §R2,
    RFC-KB-001 §3.2). Zone = th.region_zone, the household's pure LOCAL zone (already used by
    m_palette's local term and engine.py's S4 carb-attach) — a pragmatic v1 choice, NOT D4's spec'd
    blended `region` field (D1-D7 §4 line 142: zone(Q4) blended with zone(Q3) by `blend`), which has
    never been built (m_weather doesn't key on any zone yet either). Founder decision (RFC-KB-001
    §3.2): use the existing local field now; building the real blended `region` is deferred to its
    own future RFC alongside the comfort_hero/m_weather consumer (KB-F12).
    A token matches a dish when the token's words are ALL present in the dish's slug (whole-word
    match on '-'/'_' splits — a raw substring check would wrongly match 'chila' inside 'enchilada').
    Tokens describing a served-together combo (e.g. roti_sabzi_dal) have no single dish containing
    every word, so they score 0 by construction — the catalogue predates this KB structure and
    carries no meal-combo tag to match on instead.
    usage_tags gate ONLY 'Weekend' (requires th.is_weekend, unless 'Daily' is also present);
    Festival/Comfort/Recovery/Weather stay descriptive-only in v1 (deferred, KB-F10)."""
    cell = region_slot_prior.get(th.slot, {}).get(th.region_zone)
    if not cell: return 0.0
    boosts = cell.get("boosts", {})
    if not boosts: return 0.0
    default_tags = cell.get("usage_tags", [])
    overrides = cell.get("overrides", {})
    dish_words = _tok(dish.slug)
    total = 0.0
    for token, boost in boosts.items():
        tags = overrides.get(token, {}).get("usage_tags", default_tags)
        if "Weekend" in tags and "Daily" not in tags and not th.is_weekend:
            continue
        if _tok(token) <= dish_words:
            total += boost
    return total

def m_weather(dish, th, magnitude):
    """signed transient [-1,1]*magnitude applied. Resolves toward comfort tags."""
    we=set(dish.weather_affinity); rich = set(dish.richness)
    if th.weather=="rain":
        if "rainy" in we or ("deep_fried" in dish.cooking_method or "fried" in dish.cooking_method): return +magnitude
        if "raw" in dish.cooking_method: return -magnitude
    if th.weather=="hot":
        if we & R.WE_COOL: return +magnitude
        if rich & {"buttery","creamy","ghee_rich","oily"} or (dish.spice or 0)>=4: return -magnitude
    if th.weather=="cold":
        if "cold_weather" in we or rich & {"ghee_rich","buttery"}: return +magnitude
    return 0.0

# ---------- BASE ----------
def base_score(dish, th, cfg):
    W=cfg["base_weights"]["base_weights"]
    mag=cfg["weather_rules"]["magnitude"]
    p2=cfg["derivation_params"]["D2_time_route"]
    parts={}
    parts["palette"]=W["W_PALETTE"]*m_palette(dish,th,th.rho_disc)
    parts["slot"]   =W["W_SLOT"]*m_slot(dish,th)
    parts["season"] =W["W_SEASON"]*m_season(dish,th)
    parts["sig"]    =W["W_SIG"]*float(dish.sig or 0)
    parts["age"]    =W["W_AGE"]*m_age(dish,th)
    parts["house"]  =W["W_HOUSE"]*m_household(dish,th)
    parts["weather"]=W["W_WEATHER"]*m_weather(dish,th,mag)
    parts["cadence"]=W["W_CADENCE"]*m_cadence(dish,th,cfg["base_weights"]["cadence"]["k_weekend"])
    parts["prior"]  =m_prior(dish,th,cfg["knowledge_base"]["region_slot_prior"])
    # D2 effort module
    dish_effort=min((dish.total_mins or 0)/cfg["filters"]["T_CAP"],1.0)
    if th.time_route=="OUTSOURCE" or dish_effort<=th.effort_ceiling: m_eff=1.0
    else: m_eff=max(0.0,1.0-p2["p_over"]*(dish_effort-th.effort_ceiling))
    parts["effort"]=W["W_EFFORT"]*m_eff
    total=sum(parts.values())
    return total, parts

# ---------- GAIN_Q15 ----------
def _mean(xs): xs=[x for x in xs if x is not None]; return sum(xs)/len(xs) if xs else 0.0
def gs_indulgence(d):
    rich=set(d.richness)
    return _mean([1.0 if rich&{"buttery","creamy","ghee_rich","coconut_rich","oily"} else 0.0,
                  1.0 if set(d.cooking_method)&{"deep_fried","shallow_fried","dum_cooked"} else 0.0,
                  min(max(((d.heaviness or 1)-1)/2,0),1),
                  min(max(((d.calories or 30)-30)/770,0),1)])
def gs_light(d):
    rich=set(d.richness)
    return _mean([1.0 if rich&{"light","plain"} else 0.0,
                  1.0 if set(d.cooking_method)&{"steamed","boiled","grilled","raw","tempered"} else 0.0,
                  1-min(max(((d.calories or 30)-30)/770,0),1),
                  1-min(max(((d.heaviness or 1)-1)/2,0),1)])
def gs_protein(d):
    return _mean([1.0 if d.diet in ("non_veg","egg") else 0.0,
                  1.0 if d.dish_category in ("dal_lentil","kebab","egg_dish") else 0.0])

def gain_q15(dish, th, cfg):
    g=cfg["q15_weights"]; gamma=g["gamma"].get(th.objective, g["gamma"]["awesome_taste"])
    kappa=g["kappa"]["v1_value"]
    val=1.0 + kappa*(gamma["indulgence"]*gs_indulgence(dish)
                     + gamma["light"]*gs_light(dish)
                     + gamma["protein"]*gs_protein(dish))
    lo,hi=g["gain_bounds"]
    return max(lo,min(hi,val))

def score_dish(dish, th, cfg):
    base,parts=base_score(dish,th,cfg)
    gain=gain_q15(dish,th,cfg)
    return base*gain, {"base":round(base,4),"gain":round(gain,4),"modules":{k:round(v,4) for k,v in parts.items()}}
