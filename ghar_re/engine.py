"""Orchestrator: onboarding+context -> theta -> filters -> score -> plates -> assemble-7 -> support carb."""
import math
from . import profile as prof, filters as filt, scoring as sc, pairing as pr

POOL_CAP = 40   # engine note: cap dry/liquid pools before O(n*m) pairing

def recommend(dishes, ans, ctx, cfg, k=7):
    th = prof.derive_theta(ans, ctx, cfg)

    warnings=[]
    # Graceful degradation: if fasting mode is on but no dish carries the (deferred) farali flag,
    # the filter would empty the catalogue. Detect the unpopulated-flag case and surface it.
    if "fasting" in th.active_modes:
        if not any(d.farali for d in dishes.values()):
            warnings.append("FASTING mode requested but farali_compatible is unpopulated in catalogue "
                            "(deferred derivation SP-F/A5) -> fasting filter disabled to avoid empty result.")
            th.active_modes = tuple(m for m in th.active_modes if m!="fasting")

    # RFC-DIETFILTER-001: an out-of-range session_diet_scope was silently defaulted to ALL at
    # derivation time (profile.py) -- surface it here so the caller can log the anomaly.
    if th.meta.get("session_diet_scope_rejected"):
        warnings.append(f"session_diet_scope '{th.meta['session_diet_scope_requested']}' not allowed "
                        f"for diet='{th.diet}' -> defaulted to ALL for this pull.")

    # 1. FILTER + SCORE eligible dishes for this slot
    scored={}; filtered_out=0
    for d in dishes.values():
        # RFC-ERR-001: safety fails closed — a per-dish filter error excludes that
        # dish (SAFE003) and the run continues, rather than bubbling as a 500.
        try:
            ok,reason=filt.pass_filters(d,th)
        except Exception:
            filtered_out+=1; continue
        if not ok: filtered_out+=1; continue
        if th.slot not in d.meal_slots:      # slot eligibility (m_slot=0 would zero rank anyway)
            continue
        s,expl=sc.score_dish(d,th,cfg)
        scored[d.id]=(s,d,expl)

    # 2. split into pools by hero_role
    dry=[]; liquid=[]; single=[]; standalone=[]
    for s,d,expl in scored.values():
        if d.hero_role=="dry": dry.append((s,d,expl))
        elif d.hero_role=="liquid": liquid.append((s,d,expl))
        elif d.hero_role=="single": single.append((s,d,expl))
        elif d.hero_role=="standalone": standalone.append((s,d,expl))
    for pool in (dry,liquid,single,standalone): pool.sort(key=lambda t:-t[0])
    dry=dry[:POOL_CAP]; liquid=liquid[:POOL_CAP]     # POOL CAP

    # 3. form candidate plates
    plates=[]   # (plate_score, kind, members, detail)
    for sd,d,ed in dry:
        for sl,l,el in liquid:
            ok,gate=pr.allowed(d,l,cfg)
            if not ok: continue
            ps,cp=pr.plate_score(sd,sl,d,l,cfg)
            plates.append((ps,"pair",(d,l),{"compat":round(cp,3),"dry":ed,"liquid":el}))
    for ss,s,es in single:     plates.append((ss,"single",(s,),{"hero":es}))
    for ss,s,es in standalone: plates.append((ss,"standalone",(s,),{"hero":es}))
    plates.sort(key=lambda t:-t[0])

    # 4. assemble-7 (greedy + no-duplicate guard + discovery cap)
    disc_cap=math.floor(th.rho_disc*k)   # ~0 in v1
    chosen=[]; used=set(); disc_used=0
    for ps,kind,members,detail in plates:
        ids={m.id for m in members}
        if ids & used: continue                        # no-duplicate guard
        is_disc=any(m.scope_tier=="experimental" for m in members)
        if is_disc and disc_used>=disc_cap: continue
        chosen.append((ps,kind,members,detail)); used|=ids
        if is_disc: disc_used+=1
        if len(chosen)>=k: break

    # 5. attach support carb (non-standalone) + build output
    out=[]
    for rank,(ps,kind,members,detail) in enumerate(chosen,1):
        carb = None if kind=="standalone" else _default_carb(members, th, dishes)
        out.append({
            "rank":rank,"plate_score":round(ps,4),"plate_type":kind,
            "heroes":[m.name for m in members],
            "support_carb":carb,
            "why":_why(kind,members,detail),
            "breakdown":detail,
        })
    return th, out, {"warnings":warnings,"eligible":len(scored),"filtered_out":filtered_out,
                     "pools":{"dry":len(dry),"liquid":len(liquid),"single":len(single),"standalone":len(standalone)},
                     "candidate_plates":len(plates)}

def _default_carb(members, th, dishes):
    """S4 support-attach: liquid-hero type first, else region. Returns a carb dish name."""
    liquid=next((m for m in members if m.hero_role=="liquid"), None)
    name_l=(liquid.name.lower() if liquid else "")
    if any(x in name_l for x in ("rajma","sambar","rasam","kadhi","chole")): return "Steamed Rice"
    zone=th.region_zone
    if zone in ("South","East"): return "Steamed Rice"
    return "Phulka"

def _why(kind,members,detail):
    if kind=="pair":
        d,l=members
        mods=detail["dry"]["modules"]
        top=sorted(mods.items(), key=lambda kv:-kv[1])[:2]
        return f"{d.name} + {l.name}: strong "+", ".join(k for k,_ in top)+f"; pairing compat {detail['compat']:+}"
    m=members[0]; mods=detail["hero"]["modules"]
    top=sorted(mods.items(), key=lambda kv:-kv[1])[:2]
    return f"{m.name}: strong "+", ".join(k for k,_ in top)
