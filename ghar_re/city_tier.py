"""Q4 (current location) / Q3 (home_state) -> city_tier resolution (item 25).

Order: exact city match (normalized) first; else the current/home state's best
tier present in config/city_tiers_v1.csv; else tier3. A city or state absent from
the curated list is treated as smaller-market (founder decision 2026-08-01) --
matches the derivation spec's city_tier_n = {tier1:1.0, tier2:0.6, tier3:0.3}
(ghar_re_v1_0_derivation_D1_D7_FROZEN.md:95), which already treats Q4.city_tier
as a given input without specifying how to resolve it.
"""
from .config import _norm_place


def resolve_city_tier(city, state, cfg):
    ct = cfg["city_tiers"]
    if city:
        tier = ct["by_city"].get(_norm_place(city))
        if tier:
            return tier
    if state:
        tier = ct["by_state"].get(_norm_place(state))
        if tier:
            return tier
    return "tier3"
