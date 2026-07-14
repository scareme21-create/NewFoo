"""Config loader: load -> validate -> FREEZE in memory (immutable at runtime)."""
import os, yaml
from types import MappingProxyType

CONFIG_DIR = os.environ.get("GHAR_CONFIG_DIR", "/mnt/project")
_FILES = ["base_weights","q15_weights","pairing_rules","filters",
          "weather_rules","distance_weights","derivation_params"]

def _deep_freeze(o):
    if isinstance(o, dict):  return MappingProxyType({k:_deep_freeze(v) for k,v in o.items()})
    if isinstance(o, list):  return tuple(_deep_freeze(v) for v in o)
    return o

def _validate(cfg):
    bw = cfg["base_weights"]["base_weights"]
    for k in ["W_PALETTE","W_SLOT","W_WEATHER","W_AGE","W_HOUSE","W_SIG","W_SEASON","W_EFFORT"]:
        assert k in bw, f"missing base weight {k}"
    lo,hi = cfg["q15_weights"]["gain_bounds"]
    assert lo < hi, "bad gain bounds"
    assert cfg["pairing_rules"]["plate"]["lambda_pair"] >= 0
    assert cfg["filters"]["T_CAP"] > 0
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
