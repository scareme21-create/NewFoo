"""Holds the frozen catalogue + config for the process lifetime (load once, serve in-memory)."""
class _State:
    catalogue = None      # dict[id] -> Dish  (frozen after load)
    config    = None      # frozen config (MappingProxyType)
    config_stamp = None
    versions = None
    release_id = None
state = _State()
