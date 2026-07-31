"""Core Spine v1.0 §1: the meal-class distance d(a,b) and similarity kernel sim(a,b).

d(a,b) = sum_g beta_g * delta_g(a,b), block-weighted so 89 sparse tag-dims can't swamp the few
scalars (§3.6). Every beta/threshold comes from config/distance_weights.yaml -- never hard-coded.
phi(x) is never materialized as one vector; each block computes its delta directly off the two
dishes' raw attributes, per §3.1-3.5. First real consumer: RFC-CALIB-001's planted-negative
separation (d(negative, each positive) >= theta_calib_sep); future consumers (S_pref, diversity,
v2) reuse this unchanged per §7.
"""
import math
from .pairing import _cuisine_dist

_DIFFICULTY = {"easy": 0.0, "medium": 0.5, "hard": 1.0}
_THERMAL = {"frozen": 0.0, "chilled": 0.2, "room_temp": 0.5, "warm": 0.75, "hot": 1.0}
_FERMENT = {"none": 0.0, "light": 0.33, "medium": 0.66, "heavy": 1.0}

def _jaccard(a, b):
    """1 - |A n B|/|A u B|, 0 if both empty (§3.1-3.3)."""
    if not a and not b: return 0.0
    return 1 - len(a & b) / len(a | b)

def _mean_abs(pairs):
    return sum(abs(av - bv) for av, bv in pairs) / len(pairs)

def _thermal_scalar(serving_temp):
    vals = [v for v in (serving_temp or "").split(",") if v]
    mapped = [_THERMAL.get(v, 0.5) for v in vals]
    return sum(mapped) / len(mapped) if mapped else 0.5

def _ferment_scalar(fermentation):
    return _FERMENT.get(fermentation, 0.5) if fermentation else 0.0

def _ingredient_cosine_delta(a, b):
    """delta_ING = 1 - cosine(v(a),v(b)), IDF-weighted (§ NEW BLOCK -- INGREDIENT). No shared
    basis (either dish has no ingredient vector) -> maximally distant, not 0 (never fabricate
    similarity from missing data)."""
    A, B = a.ingredient_idf or {}, b.ingredient_idf or {}
    if not A or not B: return 1.0
    shared = set(A) & set(B)
    dot = sum(A[k] * B[k] for k in shared)
    na = math.sqrt(sum(v * v for v in A.values()))
    nb = math.sqrt(sum(v * v for v in B.values()))
    if na == 0 or nb == 0: return 1.0
    return 1 - max(-1.0, min(1.0, dot / (na * nb)))

def meal_class_distance(a, b, cfg):
    """d(a,b) in [0,1]. cfg carries distance_weights.yaml (beta/cuisine_hierarchy_distance/
    diet_distance) and filters.yaml's T_CAP (effort normalization, shared with BASE's m_eff)."""
    dw = cfg["distance_weights"]; beta = dw["beta"]
    chd = dw["cuisine_hierarchy_distance"]; dd = dw["diet_distance"]
    T_CAP = cfg["filters"]["T_CAP"]

    delta = {}
    # --- Sensory (§ GROUP A) ---
    delta["taste_intensity"] = _mean_abs([
        (((a.spice or 1) - 1) / 3, ((b.spice or 1) - 1) / 3),
        ((a.sweet or 0) / 3, (b.sweet or 0) / 3),
    ])
    delta["texture_TX"]   = _jaccard(set(a.texture), set(b.texture))
    delta["richness_RI"]  = _jaccard(set(a.richness), set(b.richness))
    delta["taste_TA"]     = _jaccard(set(a.primary_taste), set(b.primary_taste))
    delta["mouthfeel_MF"] = _jaccard(set(a.mouthfeel), set(b.mouthfeel))
    delta["aroma_AR"]     = _jaccard(set(a.aroma_profile), set(b.aroma_profile))
    delta["thermal_TH"]   = abs(_thermal_scalar(a.serving_temp) - _thermal_scalar(b.serving_temp))

    # --- Identity (§ GROUP E) ---
    delta["cuisine"]    = _cuisine_dist(a, b, chd)
    delta["weather_WE"] = _jaccard(set(a.weather_affinity), set(b.weather_affinity))

    # --- Ingredient (new block) ---
    delta["ING"] = _ingredient_cosine_delta(a, b)

    # --- Nutrition (§ GROUP C) ---
    delta["heaviness"] = abs(((a.heaviness or 1) - 1) / 2 - ((b.heaviness or 1) - 1) / 2)
    delta["calories"]  = abs(max(0.0, min(1.0, ((a.calories or 30) - 30) / 770))
                            - max(0.0, min(1.0, ((b.calories or 30) - 30) / 770)))

    # --- Preparation (§ GROUP B) ---
    delta["method_CM"] = _jaccard(set(a.cooking_method), set(b.cooking_method))
    delta["effort"] = _mean_abs([
        (min((a.total_mins or 0) / T_CAP, 1.0), min((b.total_mins or 0) / T_CAP, 1.0)),
        (_DIFFICULTY.get(a.difficulty, 0.5), _DIFFICULTY.get(b.difficulty, 0.5)),
    ])
    delta["ferment_FM"] = abs(_ferment_scalar(a.fermentation) - _ferment_scalar(b.fermentation))

    # --- Structure (§ GROUP D, §3.5 "Structure delta") ---
    diet_grade = dd.get(a.diet, {}).get(b.diet, 1.0)
    role_diff = 0.0 if a.hero_role == b.hero_role else 1.0
    course_diff = 0.0 if a.course_primary == b.course_primary else 1.0
    delta["role_course_diet"] = (role_diff + course_diff + diet_grade) / 3.0  # §3.5 "Structure delta"
    delta["category_DC"] = _jaccard(set((a.dish_category or "").split(",")) - {""},
                                    set((b.dish_category or "").split(",")) - {""})

    total = 0.0
    for group in beta.values():
        for key, w in group.items():
            total += w * delta[key]
    return max(0.0, min(1.0, total))

def similarity(a, b, cfg):
    """sim(a,b) = exp(-d(a,b)/tau) (§3.7)."""
    tau = cfg["distance_weights"]["kernel"]["tau"]
    return math.exp(-meal_class_distance(a, b, cfg) / tau)
