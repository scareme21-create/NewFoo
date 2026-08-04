"""Hard filters — remove ineligible dishes BEFORE scoring. Safety-first, fail-closed on allergens."""

# RFC-DIETFILTER-001: session-scoped meal-type narrowing (tighten-only). Keyed on the onboarding
# diet ceiling; ALL is always allowed (a no-op) for every diet type.
SESSION_DIET_SCOPES = {
    "veg":        frozenset({"ALL", "VEG"}),
    "eggetarian": frozenset({"ALL", "VEG", "EGG"}),
    "egg":        frozenset({"ALL", "VEG", "EGG"}),
    "non_veg":    frozenset({"ALL", "VEG", "EGG", "NON_VEG"}),
}

def session_diet_scope_allowed(diet, scope):
    """True if `scope` (ALL/VEG/EGG/NON_VEG) is within the diet ceiling's allowed set."""
    return scope in SESSION_DIET_SCOPES.get(diet, frozenset({"ALL"}))

def _diet_ok(dish, th):
    if th.diet=="veg": return dish.diet=="veg"
    if th.diet in ("eggetarian","egg"): return dish.diet in ("veg","egg")
    return True   # non_veg: all pass (meat exclusions handled separately if tagged)

def pass_filters(dish, th):
    """Return (ok:bool, reason:str|None). reason names the first failing gate."""
    # A5 fasting mode (session)
    if "fasting" in th.active_modes and not dish.farali:
        return False,"A5_fasting"
    # session veg/egg toggle upgrades restriction
    diet = th.diet
    if "veg_today" in th.active_modes: diet="veg"
    # A1 diet
    if diet=="veg" and dish.diet!="veg": return False,"A1_diet"
    if diet in ("eggetarian","egg") and dish.diet not in ("veg","egg"): return False,"A1_diet"
    # RFC-DIETFILTER-001: session meal-type filter -- hard exclude, applied AFTER the standing
    # A1 diet filter above (both must pass). th.session_diet_scope is pre-validated against the
    # diet ceiling at derivation time (profile.py), so ALL is the only value that never excludes.
    if th.session_diet_scope != "ALL" and dish.diet != th.session_diet_scope.lower():
        return False,"A1_session_scope"
    # A1 vegan (RFC-ONBOARD-001): vegan household additionally requires vegan-flagged dishes.
    # dish.vegan is a real boolean in the catalogue (not 'Y'/'N') — test the bool, fail-closed.
    if th.is_vegan and not dish.vegan: return False,"A1_vegan"
    # A2 jain
    if th.is_jain and not dish.jain: return False,"A2_jain"
    # A3 allergen (SAFETY, fail-closed: any overlap excludes)
    if th.allergens and (dish.allergens & th.allergens): return False,"A3_allergen"
    # A4 weaning (only the weaning plate; here applied when weaning_present and dish shared)
    if th.weaning_present and th.slot and not dish.weaning_safe:
        # weaning_safe may be unset in v1 seed -> approximate with spice/texture floor
        if (dish.spice or 0) > 1: return False,"A4_weaning"
    return True,None

def apply_calorie_lens(plate_cal, th, epsilon=0.10):
    """A6 optional plate-level calorie cap (opt-in)."""
    if not th.calorie_target: return True
    return plate_cal <= th.calorie_target*(1+epsilon)
