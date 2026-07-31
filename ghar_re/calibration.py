"""RFC-CALIB-001: the cold-start calibration grid. A MODE of the recommendation engine, not a
separate endpoint (calibration_matrix_spec_v1 §5) -- the SAME filters->BASE->GAIN pipeline as
normal recommend() (ghar_re/engine.py); only the assembler differs: normal assembles dry+liquid
pairs into 7 plates, this assembles single heroes into the frozen 3-expected-positive /
2-planted-negative grid (spec §1-§3). v1-inert: touches nothing in engine.recommend()'s path.

Safety invariant (spec §2, load-bearing): every returned dish -- both roles -- already passed
ALL hard filters (A1-A6) in `_eligible_pool` below, the exact same per-dish fail-closed pass as
engine.recommend() (RFC-ERR-001). A planted negative is a taste miss, never a safety exception.
"""
from . import filters as filt, scoring as sc, profile as prof, distance as dist

SLOTS = ("breakfast", "lunch", "dinner")
POSITIVE = "expected_positive"
NEGATIVE = "planted_negative"

def _eligible_pool(dishes, th, cfg):
    """Hard-filter (fail-closed per dish, RFC-ERR-001) + BASE*GAIN score every dish eligible for
    th.slot. Sorted score descending; dish.id is the final deterministic tie-break."""
    pool = []
    for d in dishes.values():
        try:
            ok, _ = filt.pass_filters(d, th)
        except Exception:
            continue
        if not ok: continue
        if th.slot not in d.meal_slots: continue
        s, expl = sc.score_dish(d, th, cfg)
        pool.append((s, d, expl))
    pool.sort(key=lambda t: (-t[0], t[1].id))
    return pool

def _expected_positives(pool, n):
    """spec §3.1: top-N by BASE*GAIN; at most 1 dish per cuisine_group cluster (three dishes
    from the same cluster teach the same lesson N times -- forbidden)."""
    chosen = []; used_groups = set()
    for _s, d, _e in pool:
        if len(chosen) >= n: break
        if d.cuisine_group in used_groups: continue
        chosen.append(d); used_groups.add(d.cuisine_group)
    return chosen

def _planted_negatives(pool, positives, th, cfg, n):
    """spec §3.2: from the post-filter pool (already safety-legal + slot-appropriate by
    construction), a planted negative must ALSO be: recognizable (sig>=sig_floor, non-
    experimental), low regional fit (m_palette<=ceiling), and meal-class-DISTANT from every
    expected-positive (d(neg,pos)>=theta_calib_sep, RFC-CALIB-001's ghar_re/distance.py) -- plus
    mutually cuisine-cluster-diverse against each OTHER (two negatives probe different
    hypotheses). Thin pools return fewer than `n`, never relax a constraint to force the count
    (Resilience spec: never sacrifice correctness for completeness)."""
    cal = cfg["calibration"]
    sig_floor = cal["sig_floor"]; palette_ceiling = cal["negative_palette_ceiling"]
    theta_sep = cal["theta_calib_sep"]

    candidates = []
    for _s, d, _e in pool:
        if d.scope_tier == "experimental": continue
        if (d.sig or 0) < sig_floor: continue
        mp = sc.m_palette(d, th, th.rho_disc)
        if mp > palette_ceiling: continue
        if any(dist.meal_class_distance(d, p, cfg) < theta_sep for p in positives): continue
        candidates.append((mp, d))
    # Deterministic canonical order: lowest palette fit first (the clearest miss), then most
    # recognizable (sig desc) as a tie-break, then dish.id as the final stable tie-break.
    candidates.sort(key=lambda t: (t[0], -(t[1].sig or 0), t[1].id))

    chosen = []; used_groups = set()
    for _mp, d in candidates:
        if len(chosen) >= n: break
        if d.cuisine_group in used_groups: continue
        chosen.append(d); used_groups.add(d.cuisine_group)
    return chosen

def assemble_calibration(dishes, ans, ctx, cfg):
    """One slot's calibration cells (ctx['slot'] selects it -- calibration is a mode on the
    per-slot recommend surface, same call shape as normal recommend). Returns (theta, cells)
    where cells = [{"dish": Dish, "cell_role": POSITIVE|NEGATIVE}, ...], deterministic, roles
    engine-assigned. Fewer than expected_positives+planted_negatives cells is a valid, thin-pool
    outcome -- never fabricated up to the frozen count."""
    th = prof.derive_theta(ans, ctx, cfg)
    cal = cfg["calibration"]
    n_pos, n_neg = cal["grid"]["expected_positives"], cal["grid"]["planted_negatives"]

    pool = _eligible_pool(dishes, th, cfg)
    positives = _expected_positives(pool, n_pos)
    negatives = _planted_negatives(pool, positives, th, cfg, n_neg)
    expl_by_id = {d.id: expl for _s, d, expl in pool}

    cells = [{"dish": d, "cell_role": POSITIVE, "explain": expl_by_id[d.id]} for d in positives] \
          + [{"dish": d, "cell_role": NEGATIVE, "explain": expl_by_id[d.id]} for d in negatives]
    return th, cells
