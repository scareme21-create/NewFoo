"""S4 pairing guardrails (hard gates + soft compat) and plate score. Carries the top-N pool cap engine note."""
from . import reference as R

RICH={"buttery","creamy","ghee_rich","coconut_rich"}

def _cuisine_dist(a,b,chd):
    """RFC-PAIR-001: the frozen 5-tier cuisine_hierarchy_distance (config/distance_weights.yaml),
    not a hand-rolled approximation. No "adjacent zone" tier — that isn't in the frozen table."""
    if a.state_origin and a.state_origin==b.state_origin: return chd["same_cuisine"]
    if a.parent_cuisine and a.parent_cuisine==b.parent_cuisine: return chd["same_parent"]
    if a.cuisine_group==b.cuisine_group: return chd["same_group"]
    za,zb=R.zone_of_group(a.cuisine_group),R.zone_of_group(b.cuisine_group)
    if za and zb and za==zb: return chd["same_broad_region"]
    return chd["else"]

def _base_cosine(a,b):
    A,B=a.base_ingredients,b.base_ingredients
    if not A or not B: return 0.0
    inter=len(A&B); import math
    return inter/ (math.sqrt(len(A))*math.sqrt(len(B)))

def allowed(d,l,cfg):
    hg=cfg["pairing_rules"]["hard_gates"]
    chd=cfg["distance_weights"]["cuisine_hierarchy_distance"]
    if hg["not_both_rich"] and (set(d.richness)&RICH) and (set(l.richness)&RICH): return False,"both_rich"
    if hg["not_same_base"] and _base_cosine(d,l) > hg["theta_base"]: return False,"same_base"
    if hg["cuisine_coherence"] and _cuisine_dist(d,l,chd) > hg["theta_region"]: return False,"cuisine_dist"
    return True,None

def compat(d,l,cfg):
    s=cfg["pairing_rules"]["soft_terms"]
    c=0.0
    d_rich=bool(set(d.richness)&RICH); l_rich=bool(set(l.richness)&RICH)
    if d_rich != l_rich: c += s["b_balance"]        # one rich + one light
    protein_liquid = l.dish_category in ("dal_lentil",) or l.diet in ("non_veg","egg")
    veg_dry = d.diet=="veg"
    if protein_liquid and veg_dry: c += s["b_protein"]
    if set(d.primary_taste) & set(l.primary_taste): c -= s["p_sametaste"]
    return max(-1.0,min(1.0,c))

def plate_score(score_d, score_l, d, l, cfg):
    lam=cfg["pairing_rules"]["plate"]["lambda_pair"]
    cp=compat(d,l,cfg)
    return (score_d+score_l)*(1+lam*cp), cp
