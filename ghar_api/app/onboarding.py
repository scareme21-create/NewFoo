"""Onboarding contract normalization (RFC-ONBOARD-001).

Translates the canonical 5-screen UI payload into the engine `ans` dict that
`ghar_re.profile.derive_theta` consumes, applying the RFC §3 mapping rules.

Design contract: for an OLD-shape payload (already engine-keyed — 3-value diet,
`ages` list, `earners`, `current_state`) this is an IDENTITY transform on `ans`,
so θ is unchanged. That is what preserves the regression criterion (§6).

Returns (ans, extras):
  ans    -> engine-ready dict (fed to derive_theta; also stored as onboarding_raw)
  extras -> {diet_choice, jain_exclusions, age_band_eldest, age_band_youngest, notes}
            (storage-only fields for migration-100 columns + human-readable flags)
"""
from ghar_re.city_tier import resolve_city_tier
# --- diet: accept 5 UI values (+ common spellings) -> canonical 5-value token ---
_DIET_TOKENS = {
    "veg": "veg", "vegetarian": "veg",
    "egg": "eggetarian", "eggetarian": "eggetarian", "eggitarian": "eggetarian",
    "non_veg": "non_veg", "non-veg": "non_veg", "nonveg": "non_veg",
    "non veg": "non_veg", "nonvegetarian": "non_veg",
    "jain": "jain", "vegan": "vegan",
}

# --- age band label -> representative integer age. The integer is arbitrary; what
#     matters is the D5 band it lands in (see _band_for in ghar_re/profile.py:
#     weaning<2, toddler<=4, child<=12, teen<=19, adult<65, senior>=65). ---
_AGE_BAND = {
    "infant": 1, "weaning": 1, "baby": 1, "0-2": 1, "6mo-2yr": 1, "<2": 1,
    "toddler": 3, "2-4": 3, "3-5": 3,
    "child": 9, "kid": 9, "5-12": 9, "6-12": 9,
    "teen": 16, "teenager": 16, "13-19": 16,
    "young_adult": 27, "young adult": 27, "18-30": 27, "20-34": 27,
    "adult": 45, "30-60": 45, "35-59": 45,
    "senior": 68, "elderly": 68, "60+": 68, "65+": 68, "60plus": 68,
}


def _age_to_int(v):
    """A UI age value -> representative int. Accepts int, band label, or 'lo-hi' range."""
    if isinstance(v, (int, float)):
        return int(v)
    s = str(v).strip().lower()
    if s in _AGE_BAND:
        return _AGE_BAND[s]
    if "-" in s:  # 'lo-hi' range -> midpoint
        lo, _, hi = s.partition("-")
        try:
            return int((int(lo) + int(hi)) / 2)
        except ValueError:
            pass
    if s.isdigit():
        return int(s)
    return 35  # last-resort neutral adult; never crashes onboarding


def _band_of(age):
    """Mirror of ghar_re.profile._band_for — for asserting/inferring in the API layer."""
    if age < 2:  return "weaning"
    if age <= 4: return "toddler"
    if age <= 12: return "child"
    if age <= 19: return "teen"
    if age < 65: return "adult"
    return "senior"


def normalize_onboarding(payload: dict, cfg):
    a = dict(payload)                 # never mutate caller's dict
    extras = {"diet_choice": None, "jain_exclusions": None,
              "age_band_eldest": None, "age_band_youngest": None, "notes": []}
    note = extras["notes"].append

    # ---- GAP 1: diet 5-values -> 3-value engine enum + orthogonal flags ----
    if a.get("diet") is not None:
        raw = _DIET_TOKENS.get(str(a["diet"]).strip().lower(), str(a["diet"]).strip().lower())
        extras["diet_choice"] = raw                      # raw 5-value pick (stored)
        if raw == "jain":
            a["diet"] = "veg"; a["is_jain"] = True
        elif raw == "vegan":
            a["diet"] = "veg"; a["is_vegan"] = True
        else:
            a["diet"] = raw                              # veg / eggetarian / non_veg unchanged

    # ---- GAP 2: granular Jain restrictions are COLLECT-ONLY. Stored here; NEVER
    #      fed to the engine filter (the engine keeps strict is_jain + jain_compatible). ----
    if a.get("jain_exclusions"):
        extras["jain_exclusions"] = list(a["jain_exclusions"])
    a.pop("jain_exclusions", None)                       # keep it out of the engine ans

    # ---- GAP 3: conditional Q2 earner count. Single skips Q2 (no earner question),
    #      and a 0/None count would distort the D1 income proxy. Coerce to a
    #      DELIBERATE FLOOR of 1 so D1 always has a valid earner count. This is a v1
    #      simplification (a single-earner floor), not a real datum — documented so a
    #      future reader doesn't mistake it for measured input. ----
    if str(a.get("household_type", "")).lower() == "single" and a.get("earners") in (None, 0):
        a["earners"] = 1
        note("earners coerced to 1 (D1-proxy floor: Single household skips Q2)")
    elif a.get("earners") in (None, 0):
        a["earners"] = 1
        note("earners coerced to 1 (D1-proxy floor: missing/zero earner count)")

    # ---- GAP 4: age eldest/youngest ranges -> ages[] (bands D5 already uses). ----
    if "ages" not in a and any(k in a for k in ("age_eldest", "age_youngest", "age")):
        eldest = a.get("age_eldest", a.get("age"))
        youngest = a.get("age_youngest", a.get("age", eldest))
        if eldest is None:
            eldest = youngest
        rep_e = _age_to_int(eldest)
        rep_y = _age_to_int(youngest)
        a["ages"] = [rep_y, rep_e] if rep_y != rep_e else [rep_y]
        extras["age_band_eldest"] = str(eldest)
        extras["age_band_youngest"] = str(youngest)
        # Beyond the RFC's letter (accepted): an infant youngest implies a weaning
        # household, so texture floor + A4 fire. Safety-forward; never downgrades.
        if _band_of(rep_y) == "weaning":
            a["weaning_present"] = True
            note(f"weaning_present inferred True (youngest band=weaning, rep age={rep_y})")

    # ---- GAP 5: Q4 phone-location skippable. Present -> derive city/tier;
    #      skipped -> fall back to home-state (Q3) for tier/region. ----
    if not a.get("current_state"):
        loc = a.get("location") or {}
        if loc.get("state"):
            a["current_state"] = loc["state"]
            if loc.get("city"): a["current_city"] = loc["city"]
        else:
            a["current_state"] = a.get("home_state")
            note("location skipped -> current_state fell back to home_state")
    a.pop("location", None)

    # ---- item 25: current_city/current_state -> city_tier, via config/city_tiers_v1.csv
    #      (D-016). Old-shape payloads that already carry a city_tier are left untouched --
    #      preserves the identity-transform/regression contract (module docstring, §6). ----
    if not a.get("city_tier"):
        a["city_tier"] = resolve_city_tier(a.get("current_city"), a.get("current_state"), cfg)

    # GAP 6 (allergens) is handled by existing slug->id resolution in main.py; no change.
    return a, extras
