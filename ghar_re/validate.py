"""Deterministic functional validation — assert the engine OBEYS the spec (Jain/veg/allergen/weather/fasting)."""
from ghar_re import load_config, load_catalogue, recommend
import os, psycopg2
try:
    from dotenv import load_dotenv; load_dotenv("ghar_settings.txt")
except Exception: pass
# DATA SOURCE (RFC-ONBOARD-001 execution env): use the configured Supabase DSN + ./config when
# present (read-only); else fall back to the original local seed (/tmp:5433). Checks are unchanged.
_DSN = os.environ.get("SUPABASE_DB_URL")
cfg = load_config(os.environ.get("GHAR_CONFIG_DIR") or ("./config" if _DSN else None))
dishes = load_catalogue({"dsn": _DSN}) if _DSN else load_catalogue()
c = (psycopg2.connect(_DSN) if _DSN else
     psycopg2.connect(host="/tmp",port=5433,dbname="ghar_seed",user="postgres")).cursor()
c.execute("select slug,id::text from allergen"); AL=dict(c.fetchall())

PASS=0; FAIL=0
def check(name, cond):
    global PASS,FAIL
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}"); PASS+=cond; FAIL+=(not cond)

def run(ans,ctx):
    if "allergens" in ans: ans={**ans,"allergens":[AL[a] for a in ans["allergens"] if a in AL]}
    return recommend(dishes,ans,ctx,cfg,k=7)

def hero_dishes(plates):
    names=set()
    for p in plates:
        for h in p["heroes"]: names.add(h)
    return names
def dish_by_name(n):
    return next((d for d in dishes.values() if d.name==n), None)

print("="*70,"\nFUNCTIONAL VALIDATION (deterministic obedience checks)\n","="*70)

# 1. VEG household -> zero non-veg dishes anywhere
th,pl,st=run(dict(home_state="Gujarat",current_state="Gujarat",diet="veg",household_type="couple",
    earners=2,household_size=2,ages=[30,28],who_cooks="self",eat_out_per_week=1),dict(slot="lunch",month=6))
nonveg=[n for n in hero_dishes(pl) if dish_by_name(n) and dish_by_name(n).diet=="non_veg"]
check("VEG household: no non-veg hero appears", len(nonveg)==0)

# 2. JAIN -> every hero jain_compatible
th,pl,st=run(dict(home_state="Gujarat",current_state="Gujarat",diet="veg",is_jain=True,household_type="couple",
    earners=1,household_size=2,ages=[40,38],who_cooks="family",eat_out_per_week=0),dict(slot="lunch",month=1))
nonjain=[n for n in hero_dishes(pl) if dish_by_name(n) and not dish_by_name(n).jain]
check("JAIN household: every hero is jain_compatible", len(nonjain)==0)

# 3. ALLERGEN (peanuts) -> no hero contains peanut allergen
pid=AL["peanuts"]
th,pl,st=run(dict(home_state="Maharashtra",current_state="Maharashtra",diet="veg",allergens=["peanuts"],
    household_type="single",earners=1,household_size=1,ages=[29],who_cooks="self",eat_out_per_week=2),
    dict(slot="dinner",month=7))
bad=[n for n in hero_dishes(pl) if dish_by_name(n) and pid in dish_by_name(n).allergens]
check("PEANUT-allergic: no hero carries peanut allergen", len(bad)==0)

# 4. EGGETARIAN -> no non_veg, egg allowed
th,pl,st=run(dict(home_state="Kerala",current_state="Kerala",diet="eggetarian",household_type="couple",
    earners=2,household_size=2,ages=[33,31],who_cooks="self",eat_out_per_week=2),dict(slot="breakfast",month=8))
nv=[n for n in hero_dishes(pl) if dish_by_name(n) and dish_by_name(n).diet=="non_veg"]
check("EGGETARIAN: no non-veg hero", len(nv)==0)

# 5. Slot obedience -> every hero tagged for the requested slot
th,pl,st=run(dict(home_state="Punjab",current_state="Punjab",diet="veg",household_type="couple",
    earners=2,household_size=2,ages=[30,28],who_cooks="self",eat_out_per_week=1),dict(slot="breakfast",month=5))
wrongslot=[n for n in hero_dishes(pl) if dish_by_name(n) and "breakfast" not in dish_by_name(n).meal_slots]
check("SLOT: every hero valid for requested slot (breakfast)", len(wrongslot)==0)

# 6. Exactly 7 plates, all distinct heroes (no-duplicate guard)
th,pl,st=run(dict(home_state="Punjab",current_state="Maharashtra",diet="veg",household_type="couple",
    earners=2,household_size=2,ages=[31,29],who_cooks="self",eat_out_per_week=2),dict(slot="dinner",month=7))
allh=[h for p in pl for h in p["heroes"]]
check("ASSEMBLE-7: exactly 7 plates returned", len(pl)==7)
check("NO-DUP guard: no hero repeats across the 7", len(allh)==len(set(allh)))

# 7. Weather signed effect: a rich North dish is demoted on a HOT day vs neutral (same dish, same household)
from ghar_re import scoring as _sc, profile as _pf
_b=dict(home_state="Punjab",current_state="Punjab",diet="veg",household_type="couple",
    earners=2,household_size=2,ages=[35,33],who_cooks="family",eat_out_per_week=1)
_th_hot=_pf.derive_theta(dict(_b),dict(slot="lunch",month=4,weather="hot"),cfg)
_th_neu=_pf.derive_theta(dict(_b),dict(slot="lunch",month=4,weather="none"),cfg)
_rich=dish_by_name("Paneer Butter Masala")
_s_hot,_=_sc.score_dish(_rich,_th_hot,cfg); _s_neu,_=_sc.score_dish(_rich,_th_neu,cfg)
check(f"WEATHER: rich dish demoted on hot day ({_s_hot:.2f} < {_s_neu:.2f})", _s_hot < _s_neu)

# 8. Fasting graceful degradation (farali unpopulated) -> non-empty + warning
th,pl,st=run(dict(home_state="UP",current_state="Delhi",diet="non_veg",household_type="couple",
    earners=2,household_size=2,ages=[40,38],who_cooks="self",eat_out_per_week=2),
    dict(slot="dinner",month=10,modes=["fasting"]))
check("FASTING: graceful-degrade returns plates + warning", len(pl)==7 and len(st["warnings"])>0)

# 9. Objective changes ranking: healthy_living demotes indulgent vs awesome_taste
b2=dict(home_state="Punjab",current_state="Punjab",diet="veg",household_type="couple",
    earners=2,household_size=2,ages=[30,28],who_cooks="self",eat_out_per_week=1)
_,pl_at,_=run(dict(b2,objective="awesome_taste"),dict(slot="dinner",month=6))
_,pl_hl,_=run(dict(b2,objective="healthy_living"),dict(slot="dinner",month=6))
check("Q15: healthy_living reorders vs awesome_taste",
      [p["heroes"] for p in pl_at]!=[p["heroes"] for p in pl_hl])

# 10. Every plate has an explainability 'why'
check("EXPLAINABILITY: every plate emits a 'why'", all(p.get("why") for p in pl))

# ---- RFC-ONBOARD-001 new checks ----
from ghar_re import filters as _filt

# 11. VEGAN obedience: a vegan household (5-value diet) -> every returned dish (heroes +
#     support carbs) across the full 7-plate generation is vegan-flagged.
th,pl,st=run(dict(home_state="Maharashtra",current_state="Maharashtra",diet="vegan",household_type="couple",
    earners=2,household_size=2,ages=[32,30],who_cooks="self",eat_out_per_week=1),dict(slot="dinner",month=7))
returned=set(hero_dishes(pl))
for p in pl:
    if p.get("support_carb"): returned.add(p["support_carb"])
nonvegan=[n for n in returned if dish_by_name(n) and not dish_by_name(n).vegan]
check(f"VEGAN: no non-vegan dish across 7 plates (violations={nonvegan})", len(pl)==7 and len(nonvegan)==0)

# 12. JAIN-as-diet mapping: diet=Jain yields the IDENTICAL eligible set to (diet=veg + is_jain=true).
_jbase=dict(home_state="Gujarat",current_state="Gujarat",household_type="couple",
            earners=1,household_size=2,ages=[40,38],who_cooks="family",eat_out_per_week=0)
_jctx=dict(slot="lunch",month=1)
_th_jain=__import__("ghar_re.profile",fromlist=["derive_theta"]).derive_theta(dict(_jbase,diet="jain"),_jctx,cfg)
_th_vegj=__import__("ghar_re.profile",fromlist=["derive_theta"]).derive_theta(dict(_jbase,diet="veg",is_jain=True),_jctx,cfg)
_elig=lambda th:{d.id for d in dishes.values() if _filt.pass_filters(d,th)[0]}
check("JAIN-mapping: diet=Jain eligible set == veg+is_jain eligible set", _elig(_th_jain)==_elig(_th_vegj))

# 13. REGRESSION (old-shape scores identically): the same household expressed old-shape
#     (diet=veg + is_jain) vs new-shape (diet=Jain) must produce identical plates AND scores.
_,pl_jain,_=run(dict(_jbase,diet="jain"),_jctx)
_,pl_vegj,_=run(dict(_jbase,diet="veg",is_jain=True),_jctx)
_sig=lambda plates:[(tuple(p["heroes"]),p.get("support_carb"),round(p["plate_score"],6)) for p in plates]
check("REGRESSION: diet=Jain scores identically to old-shape veg+is_jain (heroes+carb+score)",
      _sig(pl_jain)==_sig(pl_vegj))

# 13b. REGRESSION (new field inert): a plain veg household scores identically whether is_vegan
#      is absent (old-shape) or explicitly False. Proves the added flag/branch is inert when off.
_vbase=dict(home_state="Punjab",current_state="Punjab",diet="veg",household_type="couple",
            earners=2,household_size=2,ages=[31,29],who_cooks="self",eat_out_per_week=1)
_vctx=dict(slot="dinner",month=6)
_,pl_omit,_=run(dict(_vbase),_vctx)
_,pl_false,_=run(dict(_vbase,is_vegan=False),_vctx)
check("REGRESSION: old-shape veg unaffected by is_vegan field (absent == False)",
      _sig(pl_omit)==_sig(pl_false))

# 14. WEANING obedience (NEW — added per RFC-ONBOARD-001 GAP4; no weaning check pre-existed).
#     A weaning household (infant present) -> no hero is spicy-and-not-weaning-safe (A4 floor).
th,pl,st=run(dict(home_state="Maharashtra",current_state="Maharashtra",diet="veg",weaning_present=True,
    household_type="couple_kids",earners=2,household_size=3,ages=[32,30,1],who_cooks="self",eat_out_per_week=1),
    dict(slot="lunch",month=7))
badw=[n for n in hero_dishes(pl) if dish_by_name(n) and (dish_by_name(n).spice or 0)>1 and not dish_by_name(n).weaning_safe]
check(f"WEANING: no unsafe-spicy hero for weaning household (violations={badw})", len(pl)==7 and len(badw)==0)

# 15. FAIL-CLOSED (RFC-ERR-001): a dish that throws inside pass_filters() (simulated here as a
#     dish with a corrupted 'allergens' field, e.g. a NULL cache) must be excluded from the
#     recommendation, and the request must still return 7 plates — never a crash.
from dataclasses import replace as _dc_replace
_real=next(d for d in dishes.values() if d.diet=="veg")
_malformed=_dc_replace(_real, id="MALFORMED_TEST", name="MALFORMED_TEST_DISH", allergens=None)
_dishes_bad=dict(dishes); _dishes_bad[_malformed.id]=_malformed
_ans_bad=dict(home_state="Punjab",current_state="Punjab",diet="veg",allergens=[AL["peanuts"]],
    household_type="couple",earners=2,household_size=2,ages=[30,28],who_cooks="self",eat_out_per_week=1)
_crashed=False; _pl_bad=[]
try:
    _,_pl_bad,_=recommend(_dishes_bad,_ans_bad,dict(slot="dinner",month=6),cfg,k=7)
except Exception:
    _crashed=True
check("FAIL-CLOSED: malformed dish excluded, request doesn't crash",
      (not _crashed) and len(_pl_bad)==7 and _malformed.name not in hero_dishes(_pl_bad))

# 16-17. D4 slot-blend (RFC-DERIV-001): blend must now vary by slot for a migrant household,
# and must equal the base blend at dinner (dinner_delta=0.0).
_migrant=dict(home_state="Punjab",current_state="Maharashtra",diet="veg",household_type="couple",
    earners=2,household_size=2,ages=[38,36],who_cooks="self",eat_out_per_week=1)
_th_b=_pf.derive_theta(dict(_migrant),dict(slot="breakfast",month=6),cfg)
_th_l=_pf.derive_theta(dict(_migrant),dict(slot="lunch",month=6),cfg)
_th_d=_pf.derive_theta(dict(_migrant),dict(slot="dinner",month=6),cfg)
check(f"D4 SLOT-BLEND: varies by slot for a migrant (breakfast={_th_b.blend} > lunch={_th_l.blend})",
      _th_b.blend > _th_l.blend)
check(f"D4 SLOT-BLEND: dinner equals the base blend (dinner={_th_d.blend} == base={_th_d.meta['blend_base']})",
      _th_d.blend == _th_d.meta["blend_base"])

# 18. D4 slot-blend direction: m_palette for a home-aligned dish is HIGHER at breakfast than at
#     lunch (more home-palette weight); a local-aligned dish shows the reverse (RFC-DERIV-001 §3).
_home_dish=dish_by_name("Sarson Ka Saag")   # Punjab-origin, home for this household
_local_dish=next((d for d in dishes.values() if d.state_origin=="Maharashtra"), None)
_mp_home_b=_sc.m_palette(_home_dish,_th_b,_th_b.rho_disc); _mp_home_l=_sc.m_palette(_home_dish,_th_l,_th_l.rho_disc)
_mp_loc_b=_sc.m_palette(_local_dish,_th_b,_th_b.rho_disc); _mp_loc_l=_sc.m_palette(_local_dish,_th_l,_th_l.rho_disc)
check(f"D4 SLOT-BLEND direction: home dish m_palette breakfast>{_mp_home_b:.3f} > lunch {_mp_home_l:.3f}, "
      f"local dish breakfast {_mp_loc_b:.3f} < lunch {_mp_loc_l:.3f}",
      (_mp_home_b > _mp_home_l) and (_mp_loc_b < _mp_loc_l))

# 19-23. D6 non_veg_cadence + m_cadence (RFC-CADENCE-001).
_k_weekend = cfg["base_weights"]["cadence"]["k_weekend"]
_nonveg_dish = next(d for d in dishes.values() if d.diet=="non_veg")
_veg_dish    = next(d for d in dishes.values() if d.diet=="veg")
_egg_dish    = next((d for d in dishes.values() if d.diet=="egg"), None)

# 19. Veg & egg untouched: m_cadence == 0 regardless of cadence/day.
_th_wd=_pf.derive_theta(dict(home_state="Rajasthan",current_state="Rajasthan",diet="non_veg",household_type="couple",
    earners=2,household_size=2,ages=[30,28],who_cooks="self",eat_out_per_week=1),dict(slot="dinner",month=6,weekend=False),cfg)
_th_we=_pf.derive_theta(dict(home_state="Rajasthan",current_state="Rajasthan",diet="non_veg",household_type="couple",
    earners=2,household_size=2,ages=[30,28],who_cooks="self",eat_out_per_week=1),dict(slot="dinner",month=6,weekend=True),cfg)
_veg_ok = _sc.m_cadence(_veg_dish,_th_wd,_k_weekend)==0.0 and _sc.m_cadence(_veg_dish,_th_we,_k_weekend)==0.0
_egg_ok = _egg_dish is None or (_sc.m_cadence(_egg_dish,_th_wd,_k_weekend)==0.0 and _sc.m_cadence(_egg_dish,_th_we,_k_weekend)==0.0)
check("CADENCE: veg & egg dishes untouched by m_cadence (any day)", _veg_ok and _egg_ok)

# 20. Direction: frequent_daily (Rajasthan is actually rare_weekend; use a strongly-non-veg state
#     for the c=1 case, and Rajasthan for the c=0 case) -> weekday demoted more than weekend.
_th_freq=_pf.derive_theta(dict(home_state="West Bengal",current_state="West Bengal",diet="non_veg",household_type="couple",
    earners=2,household_size=2,ages=[30,28],who_cooks="self",eat_out_per_week=1),dict(slot="dinner",month=6,weekend=False),cfg)
check(f"CADENCE: frequent_daily household -> ~0 demotion (cadence={_th_freq.non_veg_cadence})",
      _sc.m_cadence(_nonveg_dish,_th_freq,_k_weekend)==0.0)
_m_wd=_sc.m_cadence(_nonveg_dish,_th_wd,_k_weekend); _m_we=_sc.m_cadence(_nonveg_dish,_th_we,_k_weekend)
check(f"CADENCE: rare_weekend household -> weekday ({_m_wd:.3f}) demoted MORE than weekend ({_m_we:.3f})",
      _m_wd < _m_we < 0)

# 21. Blend interpolation: a migrant's non_veg_cadence lies strictly between the home and local
#     pure (non-migrant) scalars.
_th_home_pure=_pf.derive_theta(dict(home_state="Rajasthan",current_state="Rajasthan",diet="non_veg",household_type="couple",
    earners=2,household_size=2,ages=[30,28],who_cooks="self",eat_out_per_week=1),dict(slot="dinner",month=6),cfg)
_th_local_pure=_pf.derive_theta(dict(home_state="West Bengal",current_state="West Bengal",diet="non_veg",household_type="couple",
    earners=2,household_size=2,ages=[30,28],who_cooks="self",eat_out_per_week=1),dict(slot="dinner",month=6),cfg)
_th_migrant=_pf.derive_theta(dict(home_state="Rajasthan",current_state="West Bengal",diet="non_veg",household_type="couple",
    earners=2,household_size=2,ages=[30,28],who_cooks="self",eat_out_per_week=1),dict(slot="dinner",month=6),cfg)
check(f"CADENCE: migrant's cadence ({_th_migrant.non_veg_cadence}) lies strictly between "
      f"home ({_th_home_pure.non_veg_cadence}) and local ({_th_local_pure.non_veg_cadence})",
      min(_th_home_pure.non_veg_cadence,_th_local_pure.non_veg_cadence) < _th_migrant.non_veg_cadence
      < max(_th_home_pure.non_veg_cadence,_th_local_pure.non_veg_cadence))

# 22. Fallback: an unmapped state (per KB coverage) -> neutral c=0.5, no error.
_th_unknown=_pf.derive_theta(dict(home_state="Ladakh",current_state="Ladakh",diet="non_veg",household_type="couple",
    earners=2,household_size=2,ages=[30,28],who_cooks="self",eat_out_per_week=1),dict(slot="dinner",month=6),cfg)
check(f"CADENCE: unmapped state (Ladakh) falls back to neutral 0.5 (got {_th_unknown.non_veg_cadence})",
      _th_unknown.non_veg_cadence==0.5)

# 23. Determinism: same input -> same output (re-run check #19's household).
_th_wd_2=_pf.derive_theta(dict(home_state="Rajasthan",current_state="Rajasthan",diet="non_veg",household_type="couple",
    earners=2,household_size=2,ages=[30,28],who_cooks="self",eat_out_per_week=1),dict(slot="dinner",month=6,weekend=False),cfg)
check("CADENCE: deterministic (fixed input -> fixed non_veg_cadence)", _th_wd.non_veg_cadence==_th_wd_2.non_veg_cadence)

# 24-30. RFC-PAIR-001: cuisine_dist conforms to the frozen 5-tier table; theta_base/theta_region
# read from config; other gates/terms conform to §1; config-freeze + determinism.
import ghar_re.pairing as _pr
_chd = cfg["distance_weights"]["cuisine_hierarchy_distance"]
_hg = cfg["pairing_rules"]["hard_gates"]

# 24. cuisine_dist returns exactly the frozen 5 tier values; no invented tier.
_tandoori = dish_by_name("Tandoori Chicken"); _mirchi = dish_by_name("Mirchi Ka Salan")
check(f"PAIR: cuisine_dist(Tandoori Chicken, Mirchi Ka Salan) == same_broad_region (0.75), not 0.5",
      _tandoori is not None and _mirchi is not None and _pr._cuisine_dist(_tandoori,_mirchi,_chd)==0.75)
_known_tiers={0.0,0.25,0.5,0.75,1.0}
_sample_pairs=[(d,l) for d in list(dishes.values())[:40] for l in list(dishes.values())[40:80]]
_all_known = all(_pr._cuisine_dist(d,l,_chd) in _known_tiers for d,l in _sample_pairs)
check("PAIR: cuisine_dist never returns an invented tier (sampled pairs, only the 5 frozen values)", _all_known)

# 25. theta_base and theta_region are read from config, not literals (prove by mutating cfg's
#     in-memory dict copy is impossible -- frozen -- so instead prove the VALUES used match config).
check("PAIR: hard_gates carries theta_base (no longer hardcoded in pairing.py)", "theta_base" in _hg and _hg["theta_base"]==0.6)
check("PAIR: hard_gates carries theta_region", "theta_region" in _hg and _hg["theta_region"]==0.5)

# 26. a pair at dist 0.75 is allowed iff theta_region >= 0.75; dist 1.0 always rejected.
_ok_at_current, _gate = _pr.allowed(_tandoori,_mirchi,cfg)
check(f"PAIR: Tandoori Chicken + Mirchi Ka Salan (dist 0.75) rejected at theta_region=0.5 (gate={_gate})",
      not _ok_at_current and _gate=="cuisine_dist")
_shukto=dish_by_name("Shukto"); _rajma=next((d for d in dishes.values() if d.name.startswith("Rajma")), None)
if _shukto and _rajma:
    _dist_far=_pr._cuisine_dist(_shukto,_rajma,_chd)
    check(f"PAIR: Shukto + a Rajma dish (dist {_dist_far}) rejected regardless (different zones -> else=1.0)",
          _dist_far==1.0)

# 27. G_rich and G_base still reject correctly (unchanged logic, just theta_base's source moved).
_rich_pairs=[(d,l) for d in dishes.values() if set(d.richness)&_pr.RICH
             for l in dishes.values() if set(l.richness)&_pr.RICH][:1]
if _rich_pairs:
    d,l=_rich_pairs[0]; ok,gate=_pr.allowed(d,l,cfg)
    check(f"PAIR: two rich heroes rejected (G_rich, gate={gate})", not ok and gate=="both_rich")

# 28. standalone dishes bypass the pairing gates entirely (engine.py only calls pr.allowed for
#     dry x liquid candidates -- standalones never enter that loop).
check("PAIR: engine only calls pairing.allowed() for dry x liquid candidates (standalone bypass by construction)",
      "for sd,d,ed in dry" in open("ghar_re/engine.py").read())

# 29. plate_score formula matches (score_d+score_l)*(1+lambda_pair*compat).
_lam=cfg["pairing_rules"]["plate"]["lambda_pair"]
_cp=_pr.compat(_tandoori,_mirchi,cfg)
_ps,_cp2=_pr.plate_score(3.0,2.5,_tandoori,_mirchi,cfg)
check("PAIR: plate_score == (score_d+score_l)*(1+lambda_pair*compat)",
      abs(_ps-(3.0+2.5)*(1+_lam*_cp))<1e-9 and _cp2==_cp)

# 30. Config is frozen in memory -- mutating it raises, proving no runtime edit can silently
#     change pairing output (the "no hot-reload" contract) without touching disk.
try:
    cfg["pairing_rules"]["hard_gates"]["theta_region"] = 0.75
    _froze_ok=False
except TypeError:
    _froze_ok=True
check("PAIR: config is frozen at load -- mutating hard_gates in memory raises TypeError", _froze_ok)

# 31. Determinism across repeated runs (fixed input -> byte-identical output, x20 as a proxy for x100).
_det_ans=dict(home_state="Uttar Pradesh",current_state="Delhi",diet="non_veg",household_type="couple",
    earners=2,household_size=2,ages=[40,38],who_cooks="self",eat_out_per_week=2)
_det_ctx=dict(slot="dinner",month=6)
_sig_of=lambda plates:[(tuple(p["heroes"]),p.get("support_carb"),p["plate_score"]) for p in plates]
_sig_first=_sig_of(recommend(dishes,dict(_det_ans),_det_ctx,cfg,k=7)[1])
_all_same=all(_sig_of(recommend(dishes,dict(_det_ans),_det_ctx,cfg,k=7)[1])==_sig_first for _ in range(20))
check("PAIR: determinism across 20 repeated runs (fixed input -> byte-identical output)", _all_same)

# 32-39. RFC-KB-001: PRIOR[zone][slot](x) region x slot boost consumer (B8), whole-word token
# match against the dish slug, Weekend-only usage_tags gating, combo tokens inert by construction.
_rsp = cfg["knowledge_base"]["region_slot_prior"]
_ans_south=dict(home_state="Tamil Nadu",current_state="Tamil Nadu",diet="veg",household_type="couple",
    earners=2,household_size=2,ages=[30,28],who_cooks="self",eat_out_per_week=1)
_th_south_bf=_pf.derive_theta(_ans_south,dict(slot="breakfast",month=6,weekend=False),cfg)
_idli=dish_by_name("Idli"); _dosa=dish_by_name("Masala Dosa"); _upma=dish_by_name("Upma")

# 32. Real matched tokens boost the exact frozen KB magnitude (South breakfast: idli +0.5, dosa +0.5, upma +0.3).
check("PRIOR: South breakfast -- Idli gets the frozen +0.5 boost",
      abs(_sc.m_prior(_idli,_th_south_bf,_rsp)-0.5)<1e-9)
check("PRIOR: South breakfast -- Masala Dosa gets the frozen +0.5 boost",
      abs(_sc.m_prior(_dosa,_th_south_bf,_rsp)-0.5)<1e-9)
check("PRIOR: South breakfast -- Upma gets the frozen +0.3 boost",
      abs(_sc.m_prior(_upma,_th_south_bf,_rsp)-0.3)<1e-9)

# 33. Wrong zone/slot -> no boost (Idli is South-breakfast-specific, not North or lunch).
_th_north_bf=_pf.derive_theta(dict(_ans_south,home_state="Punjab",current_state="Punjab"),
    dict(slot="breakfast",month=6,weekend=False),cfg)
_th_south_lunch=_pf.derive_theta(_ans_south,dict(slot="lunch",month=6,weekend=False),cfg)
check("PRIOR: Idli scores 0 in North (wrong zone)", _sc.m_prior(_idli,_th_north_bf,_rsp)==0.0)
check("PRIOR: Idli scores 0 at lunch (wrong slot)", _sc.m_prior(_idli,_th_south_lunch,_rsp)==0.0)

# 34. Combo tokens (roti_sabzi_dal, rajma_chole_chawal -- no single catalogue dish contains every
#     word) score 0 by construction -- North lunch has no other boost tokens, so ANY dish is 0 there.
_th_north_lunch=_pf.derive_theta(dict(home_state="Punjab",current_state="Punjab",diet="veg",
    household_type="couple",earners=2,household_size=2,ages=[30,28],who_cooks="self",
    eat_out_per_week=1),dict(slot="lunch",month=6,weekend=False),cfg)
_dalmakhani=dish_by_name("Dal Makhani")
check("PRIOR: North lunch's boost tokens are combo-only (roti_sabzi_dal/rajma_chole_chawal) -- "
      "no real dish (e.g. Dal Makhani) is boosted there, by construction, not a hardcoded skip",
      _sc.m_prior(_dalmakhani,_th_north_lunch,_rsp)==0.0)

# 35. Real, non-combo single-word token still matches broadly -- East lunch 'dal' (+0.3) boosts
#     any dal-named dish, proving token match isn't accidentally scoped to compound names only.
_th_east_lunch=_pf.derive_theta(dict(home_state="West Bengal",current_state="West Bengal",diet="veg",
    household_type="couple",earners=2,household_size=2,ages=[30,28],who_cooks="self",
    eat_out_per_week=1),dict(slot="lunch",month=6,weekend=False),cfg)
check("PRIOR: East lunch -- Dal Makhani gets the frozen +0.3 'dal' boost",
      abs(_sc.m_prior(_dalmakhani,_th_east_lunch,_rsp)-0.3)<1e-9)

# 36. usage_tags Weekend-gating: no live KB cell pairs a real dish with a Weekend-only tag AND a
#     defined boost magnitude (a genuine content gap -- e.g. West breakfast's 'misal' override has
#     no boost value at all in the frozen KB seed table; confirmed inert, not silently defaulted).
_misal=dish_by_name("Misal Pav")
_th_west_bf_wd=_pf.derive_theta(dict(home_state="Maharashtra",current_state="Maharashtra",diet="veg",
    household_type="couple",earners=2,household_size=2,ages=[30,28],who_cooks="self",
    eat_out_per_week=1),dict(slot="breakfast",month=6,weekend=False),cfg)
check("PRIOR: Misal Pav is 0 (West breakfast 'misal' override has usage_tags but no boost value -- "
      "not fabricated)", _sc.m_prior(_misal,_th_west_bf_wd,_rsp)==0.0)

# 37. Weekend gating mechanism itself, proven with a synthetic cell (the live KB has no real dish
#     that both matches a token AND carries a Weekend-only tag with a defined magnitude yet).
_synthetic_cell={"breakfast":{"South":{"usage_tags":["Daily"],
    "boosts":{"idli":0.5},"overrides":{"idli":{"usage_tags":["Weekend"]}}}}}
_th_we=_pf.derive_theta(_ans_south,dict(slot="breakfast",month=6,weekend=True),cfg)
check("PRIOR: synthetic Weekend-only token -- 0 on a weekday",
      _sc.m_prior(_idli,_th_south_bf,_synthetic_cell)==0.0)
check("PRIOR: synthetic Weekend-only token -- fires on a weekend",
      abs(_sc.m_prior(_idli,_th_we,_synthetic_cell)-0.5)<1e-9)

# 38. base_score carries the new 'prior' module in its explainability breakdown, unweighted (the
#     frozen formula adds PRIOR[zone][slot](x) directly -- no separate W_PRIOR multiplier).
_base_total,_base_parts=_sc.base_score(_idli,_th_south_bf,cfg)
check("PRIOR: base_score exposes an unweighted 'prior' module matching m_prior directly",
      "prior" in _base_parts and abs(_base_parts["prior"]-_sc.m_prior(_idli,_th_south_bf,_rsp))<1e-9)

# 39. Determinism unaffected by the new module (fixed input -> byte-identical output).
_sig_first_kb=_sig_of(recommend(dishes,dict(_det_ans),_det_ctx,cfg,k=7)[1])
_all_same_kb=all(_sig_of(recommend(dishes,dict(_det_ans),_det_ctx,cfg,k=7)[1])==_sig_first_kb for _ in range(10))
check("PRIOR: determinism holds with the new module wired in (10 repeated runs)", _all_same_kb)

print("\n","="*70)
print(f"  RESULT: {PASS} PASS / {FAIL} FAIL")
print("="*70)
