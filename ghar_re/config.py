"""Config loader: load -> validate -> FREEZE in memory (immutable at runtime)."""
import csv, os, yaml
from types import MappingProxyType

CONFIG_DIR = os.environ.get("GHAR_CONFIG_DIR", "/mnt/project")
_FILES = ["base_weights","q15_weights","pairing_rules","filters",
          "weather_rules","distance_weights","derivation_params","knowledge_base","calibration"]
_CITY_TIERS_FILE = "city_tiers_v1.csv"
_TIER_OF_INT = {"1": "tier1", "2": "tier2", "3": "tier3"}

def _norm_place(s):
    return " ".join(str(s).strip().lower().split())

def _load_city_tiers(d):
    """config/city_tiers_v1.csv (city_name,state,tier) -> {by_city, by_state} (item 25).
    by_state uses the best tier present in that state (any tier1 city -> tier1; else
    tier2 if any; founder decision 2026-08-01) since the CSV has no state-level column."""
    by_city, state_tiers = {}, {}
    with open(os.path.join(d, _CITY_TIERS_FILE), newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows, f"{_CITY_TIERS_FILE} is empty"
    for row in rows:
        tier = _TIER_OF_INT.get(row["tier"].strip())
        assert tier, f"{_CITY_TIERS_FILE}: bad tier value {row['tier']!r} for {row['city_name']}"
        city_key = _norm_place(row["city_name"])
        assert city_key not in by_city, f"{_CITY_TIERS_FILE}: duplicate city {row['city_name']!r}"
        by_city[city_key] = tier
        state_tiers.setdefault(_norm_place(row["state"]), set()).add(tier)
    by_state = {s: next(t for t in ("tier1", "tier2", "tier3") if t in tiers)
                for s, tiers in state_tiers.items()}
    return {"by_city": by_city, "by_state": by_state}

def _deep_freeze(o):
    if isinstance(o, dict):  return MappingProxyType({k:_deep_freeze(v) for k,v in o.items()})
    if isinstance(o, list):  return tuple(_deep_freeze(v) for v in o)
    return o

def _validate(cfg):
    bw = cfg["base_weights"]["base_weights"]
    for k in ["W_PALETTE","W_SLOT","W_WEATHER","W_AGE","W_HOUSE","W_SIG","W_SEASON","W_EFFORT","W_CADENCE",
              "W_CUISINE_PREF","PALETTE_DAMP_ON_CUISINE"]:
        assert k in bw, f"missing base weight {k}"
    assert cfg["base_weights"]["cadence"]["k_weekend"] >= 0, "bad k_weekend"
    lo,hi = cfg["q15_weights"]["gain_bounds"]
    assert lo < hi, "bad gain bounds"
    assert cfg["pairing_rules"]["plate"]["lambda_pair"] >= 0
    assert cfg["pairing_rules"]["hard_gates"]["theta_base"] > 0, "missing theta_base"
    assert cfg["filters"]["T_CAP"] > 0
    kb = cfg["knowledge_base"]
    assert {"breakfast","lunch","dinner"} <= set(kb["region_slot_prior"].keys()), "KB region_slot_prior missing a meal slot"
    assert {"strongly_veg","mixed","strongly_non_veg"} <= set(kb["community_diet_default"].keys()), "KB community_diet_default missing a lean category"
    assert len(kb["negative_priors"]) > 0, "KB negative_priors is empty"
    assert len(kb["comfort_hero"]) > 0, "KB comfort_hero is empty"
    cal = cfg["calibration"]
    assert cal["grid"]["expected_positives"] > 0 and cal["grid"]["planted_negatives"] > 0, "bad calibration grid counts"
    assert 0 <= cal["sig_floor"] <= 1, "bad calibration sig_floor"
    assert 0 <= cal["negative_palette_ceiling"] <= 1, "bad calibration negative_palette_ceiling"
    assert 0 <= cal["theta_calib_sep"] <= 1, "bad calibration theta_calib_sep"
    # RFC-KB-001 §4.1: usage_tags must stay a subset of KB §R2's canonical tag set -- the config
    # is derived FROM the frozen KB, never a divergent source (fails loud on any stray tag).
    _CANON_TAGS = {"Daily","Weekend","Festival","Weather","Comfort","Recovery"}
    for _slot,_zones in kb["region_slot_prior"].items():
        for _zone,_cell in _zones.items():
            _tags = set(_cell.get("usage_tags",[]))
            for _ov in _cell.get("overrides",{}).values():
                _tags |= set(_ov.get("usage_tags",[]))
            assert _tags <= _CANON_TAGS, f"KB region_slot_prior[{_slot}][{_zone}] has non-canonical usage_tags {_tags-_CANON_TAGS}"
    assert cfg["city_tiers"]["by_city"], "city_tiers has no cities loaded"
    # config-version stamp (audit)
    cfg["_stamp"] = {f: cfg[f].get("config_version") for f in _FILES}
    cfg["_stamp"]["city_tiers_v1"] = f"{len(cfg['city_tiers']['by_city'])} cities"
    return cfg

def load_config(config_dir=None):
    d = config_dir or CONFIG_DIR
    cfg = {}
    for f in _FILES:
        cfg[f] = yaml.safe_load(open(os.path.join(d, f+".yaml")))
    cfg["city_tiers"] = _load_city_tiers(d)
    cfg = _validate(cfg)
    return _deep_freeze(cfg)   # frozen: any write raises
