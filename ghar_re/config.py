"""Config loader: load -> validate -> FREEZE in memory (immutable at runtime)."""
import os, yaml
from types import MappingProxyType

CONFIG_DIR = os.environ.get("GHAR_CONFIG_DIR", "/mnt/project")
_FILES = ["base_weights","q15_weights","pairing_rules","filters",
          "weather_rules","distance_weights","derivation_params","knowledge_base","calibration"]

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
    # config-version stamp (audit)
    cfg["_stamp"] = {f: cfg[f].get("config_version") for f in _FILES}
    return cfg

def load_config(config_dir=None):
    d = config_dir or CONFIG_DIR
    cfg = {}
    for f in _FILES:
        cfg[f] = yaml.safe_load(open(os.path.join(d, f+".yaml")))
    cfg = _validate(cfg)
    return _deep_freeze(cfg)   # frozen: any write raises
