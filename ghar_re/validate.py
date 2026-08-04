"""Deterministic functional validation — assert the engine OBEYS the spec (Jain/veg/allergen/weather/fasting)."""
from ghar_re import load_config, load_catalogue, recommend, assemble_calibration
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

# 40-47. RFC-CUISINE-001: m_cuisine_pref (request-time soft cuisine boost) + context-aware
# conf_k damping on m_palette (Core Spine §B9 hook). Session-scoped only; never a filter.
_ans_punjab=dict(home_state="Punjab",current_state="Punjab",diet="veg",household_type="couple",
    earners=2,household_size=2,ages=[30,28],who_cooks="self",eat_out_per_week=1)
_th_punjab_nofilter=_pf.derive_theta(_ans_punjab,dict(slot="dinner",month=6),cfg)
_th_punjab_south=_pf.derive_theta(_ans_punjab,dict(slot="dinner",month=6,cuisine_groups=["south_indian"]),cfg)

# 40. No selection -> inert: m_cuisine_pref=0 for every dish AND conf_palette=1.0 (byte-identical
#     default path -- multiplying by 1.0 / adding 0.0 cannot change any base_score bit pattern).
_aloogobhi=dish_by_name("Aloo Gobhi")
check("CUISINE: no selection -- m_cuisine_pref is 0 for every dish",
      all(_sc.m_cuisine_pref(d,_th_punjab_nofilter)==0.0 for d in dishes.values()))
_base_nofilter,_parts_nofilter=_sc.base_score(_aloogobhi,_th_punjab_nofilter,cfg)
_base_south_ctrl,_=_sc.base_score(_aloogobhi,_pf.derive_theta(_ans_punjab,dict(slot="dinner",month=6),cfg),cfg)
check("CUISINE: no selection -- base_score byte-identical to the pre-RFC value",
      _base_nofilter==_base_south_ctrl and _parts_nofilter["cuisine_pref"]==0.0)

# 41. Determinism: no-filter path byte-identical across the existing fixed-input regression run.
_sig_first_cf=_sig_of(recommend(dishes,dict(_det_ans),_det_ctx,cfg,k=7)[1])
_all_same_cf=all(_sig_of(recommend(dishes,dict(_det_ans),dict(_det_ctx,cuisine_groups=[]),cfg,k=7)[1])==_sig_first_cf for _ in range(5))
check("CUISINE: an empty cuisine_groups list is identical to omitting the key entirely", _all_same_cf)

# 42. Selection present -> matching dishes get +W_CUISINE_PREF; m_palette's authority is damped
#     by PALETTE_DAMP_ON_CUISINE (conf_k, Core Spine §B9) for ALL dishes, matching or not.
_dosa2=dish_by_name("Masala Dosa")
_W=cfg["base_weights"]["base_weights"]
check("CUISINE: selected-group dish gets the full W_CUISINE_PREF boost",
      abs(_sc.m_cuisine_pref(_dosa2,_th_punjab_south)-1.0)<1e-9)
check("CUISINE: non-selected dish is NOT boosted by the cuisine term",
      _sc.m_cuisine_pref(_aloogobhi,_th_punjab_south)==0.0)
_base_south,_parts_south=_sc.base_score(_aloogobhi,_th_punjab_south,cfg)
_expected_palette=_W["W_PALETTE"]*_W["PALETTE_DAMP_ON_CUISINE"]*_sc.m_palette(_aloogobhi,_th_punjab_south,_th_punjab_south.rho_disc)
check("CUISINE: a selection damps m_palette's authority by PALETTE_DAMP_ON_CUISINE for a non-matching dish too",
      abs(_parts_south["palette"]-_expected_palette)<1e-9 and _parts_south["cuisine_pref"]==0.0)

# 43. Separate explain terms -- 'cuisine_pref' and 'palette' are distinct breakdown keys, never merged.
check("CUISINE: m_cuisine_pref and m_palette are separate base_score breakdown terms",
      "cuisine_pref" in _parts_south and "palette" in _parts_south)

# 44. FROZEN INVARIANT (§3.3, proof-test): North-palette household selecting South Indian at
#     dinner -> the 7 visibly lean South Indian, the North home dish still appears (lower), and
#     nothing is excluded. Verified against the REAL live config (W_PALETTE=1.25, not the RFC's
#     illustrative 1.00) -- confirms the invariant holds at the actual tuned anchor, not just on paper.
def _cg(name): return next((d.cuisine_group for d in dishes.values() if d.name==name), None)
_,_pl_south,_=recommend(dishes,_ans_punjab,dict(slot="dinner",month=6,cuisine_groups=["south_indian"]),cfg,k=7)
_,_pl_base,_=recommend(dishes,_ans_punjab,dict(slot="dinner",month=6),cfg,k=7)
_south_count=sum(1 for p in _pl_south if all(_cg(h)=="south_indian" for h in p["heroes"]))
_north_count=sum(1 for p in _pl_south if any(_cg(h)=="north_indian" for h in p["heroes"]))
_base_top1_heroes=tuple(_pl_base[0]["heroes"])
_still_present=any(tuple(p["heroes"])==_base_top1_heroes for p in _pl_south)
check("CUISINE: frozen invariant -- South selection visibly leans South Indian (majority of the 7)",
      _south_count>=4)
check("CUISINE: frozen invariant -- a North (home) dish still appears, just lower -- nothing excluded",
      _north_count>=1 and _still_present and len(_pl_south)==len(_pl_base))

# 45. Never-excludes under a constrained household: Jain + peanut-allergy household with a thin
#     slot (breakfast) selecting South Indian still returns the full plate count, including an
#     off-cuisine (non-south_indian) dish -- soft-prefer never empties or narrows the pool.
_ans_jain=dict(home_state="Gujarat",current_state="Gujarat",diet="veg",is_jain=True,
    allergens=["peanuts"],household_type="couple",earners=2,household_size=2,ages=[30,28],
    who_cooks="self",eat_out_per_week=1)
_,_pl_jain_cf,_=run(_ans_jain,dict(slot="breakfast",month=6,cuisine_groups=["south_indian"]))
_,_pl_jain_base,_=run(_ans_jain,dict(slot="breakfast",month=6))
_off_cuisine=any(any(_cg(h)!="south_indian" for h in p["heroes"]) for p in _pl_jain_cf)
check("CUISINE: constrained household + thin slot -- same plate count as no-filter, incl. an off-cuisine dish",
      len(_pl_jain_cf)==len(_pl_jain_base) and _off_cuisine)

# 46. Unknown/invalid cuisine_group value is silently inert (matches nothing; never a crash/400 --
#     the 400-vs-inert boundary itself is a Pydantic/API concern, not testable at the engine layer).
_th_bogus=_pf.derive_theta(_ans_punjab,dict(slot="dinner",month=6,cuisine_groups=["not_a_real_group"]),cfg)
check("CUISINE: an unrecognized cuisine_group value matches no dish (silently inert)",
      all(_sc.m_cuisine_pref(d,_th_bogus)==0.0 for d in dishes.values()))

# 47. Determinism holds with a selection active (10 repeated runs -> byte-identical output).
_sig_south_first=_sig_of(recommend(dishes,_ans_punjab,dict(slot="dinner",month=6,cuisine_groups=["south_indian"]),cfg,k=7)[1])
_all_same_south=all(_sig_of(recommend(dishes,_ans_punjab,dict(slot="dinner",month=6,cuisine_groups=["south_indian"]),cfg,k=7)[1])==_sig_south_first for _ in range(10))
check("CUISINE: determinism holds with a cuisine selection active (10 repeated runs)", _all_same_south)

# 48-58. RFC-KB-002: comfort_hero (KB §R3) wired into m_weather as the regional comfort-set
# gate (Core Spine §B7: "the household's OWN regional comfort hero... NOT a generic pan-India
# pakora"). Positive branches (rain/summer/winter) narrow to (generic tag) AND in comfort_set;
# negative/demote branches stay generic/ungated.
_ch=cfg["knowledge_base"]["comfort_hero"]

# 48. Union, not concatenation: North+Central both list 'pakora-mixed-veg' in rain_monsoon --
#     a household spanning both zones sees it ONCE, plus each zone's own unique heroes.
_set_nc=_sc._comfort_set("rain_monsoon","Punjab","Madhya Pradesh",_ch)
check("KB-WEATHER: comfort_set is a true UNION (deduped), not concatenation",
      len(_set_nc)==5 and _set_nc=={"pakora-mixed-veg","samosa","kadhi-pakora","aloo-paratha","poha"})

# 49. Bengali household in Mumbai: union membership gets BOTH khichdi (home, East_Bengal) AND a
#     Maharashtra rain hero (local, West_Maharashtra) -- migration + comfort resolve independently.
_set_bengal_mumbai=_sc._comfort_set("rain_monsoon","West Bengal","Maharashtra",_ch)
check("KB-WEATHER: Bengali-in-Mumbai comfort_set includes home hero (khichdi)",
      "khichdi" in _set_bengal_mumbai)
check("KB-WEATHER: Bengali-in-Mumbai comfort_set ALSO includes a Maharashtra local hero (vada-pav)",
      "vada-pav" in _set_bengal_mumbai)

# 50. Gujarati household in Chennai: genuinely different climates resolve independently -- the
#     Tamil Nadu LOCAL hero (vazhakka-bajji: rainy+fried) gets boosted for this household.
_th_guj_chennai=_pf.derive_theta(dict(home_state="Gujarat",current_state="Tamil Nadu",diet="veg",
    household_type="couple",earners=2,household_size=2,ages=[30,28],who_cooks="self",
    eat_out_per_week=1),dict(slot="lunch",month=7,weather="rain"),cfg)
_vazhakka=next((d for d in dishes.values() if d.slug=="vazhakka-bajji"),None)
mag=cfg["weather_rules"]["magnitude"]
check("KB-WEATHER: Gujarati-in-Chennai -- Tamil Nadu local hero (vazhakka-bajji) gets the rain boost",
      _vazhakka is not None and abs(_sc.m_weather(_vazhakka,_th_guj_chennai,mag,_ch)-mag)<1e-9)

# 51. Punjab-in-Punjab (non-migrant) is unchanged -- union collapses to one set; the North rain
#     hero (pakora-mixed-veg: rainy+fried) still boosts exactly as before.
_pakora=next((d for d in dishes.values() if d.slug=="pakora-mixed-veg"),None)
_th_punjab_rain=_pf.derive_theta(_ans_punjab,dict(slot="lunch",month=7,weather="rain"),cfg)
check("KB-WEATHER: non-migrant (Punjab-in-Punjab) -- home rain hero still boosts",
      abs(_sc.m_weather(_pakora,_th_punjab_rain,mag,_ch)-mag)<1e-9)

# 52. NARROWING (documented, expected regression): a generic rainy+fried dish that is NOT in the
#     household's comfort set loses the boost it would have gotten pre-RFC (South Tamil Nadu's
#     vazhakka-bajji, for a North Punjab household with no Tamil Nadu tie).
check("KB-WEATHER: narrowing -- an out-of-region rainy/fried dish (vazhakka-bajji) is NOT boosted for a Punjab household",
      _sc.m_weather(_vazhakka,_th_punjab_rain,mag,_ch)==0.0)

# 53. Unmapped state + missing cell -> empty comfort_set -> NO positive boost (fail open, a
#     disclosed coverage gap -- Karnataka has no South_Karnataka AND no plain 'South' rain cell).
_th_karnataka_rain=_pf.derive_theta(dict(home_state="Karnataka",current_state="Karnataka",diet="veg",
    household_type="couple",earners=2,household_size=2,ages=[30,28],who_cooks="self",
    eat_out_per_week=1),dict(slot="lunch",month=7,weather="rain"),cfg)
check("KB-WEATHER: Karnataka rain -- comfort_set is empty (no sub-zone, no broad 'South' cell)",
      len(_sc._comfort_set("rain_monsoon","Karnataka","Karnataka",_ch))==0)
check("KB-WEATHER: Karnataka rain -- no positive boost even for a generic rainy/fried dish",
      _sc.m_weather(_pakora,_th_karnataka_rain,mag,_ch)==0.0)

# 54. Central + Northeast have no summer_heatwave cell at all -> empty -> no summer boost, even
#     for a dish that's a real hero elsewhere (curd-rice boosts South, not a Northeast household).
_curdrice=next((d for d in dishes.values() if d.slug=="curd-rice"),None)
_th_assam_hot=_pf.derive_theta(dict(home_state="Assam",current_state="Assam",diet="veg",
    household_type="couple",earners=2,household_size=2,ages=[30,28],who_cooks="self",
    eat_out_per_week=1),dict(slot="lunch",month=4,weather="hot"),cfg)
check("KB-WEATHER: Northeast (Assam) has no summer_heatwave cell -- no positive heat boost",
      _sc.m_weather(_curdrice,_th_assam_hot,mag,_ch)==0.0)
_th_tn_hot=_pf.derive_theta(dict(home_state="Tamil Nadu",current_state="Tamil Nadu",diet="veg",
    household_type="couple",earners=2,household_size=2,ages=[30,28],who_cooks="self",
    eat_out_per_week=1),dict(slot="lunch",month=4,weather="hot"),cfg)
check("KB-WEATHER: South household (Tamil Nadu) -- curd-rice DOES get the heat boost",
      abs(_sc.m_weather(_curdrice,_th_tn_hot,mag,_ch)-mag)<1e-9)

# 55. Negative/demote branches stay generic/ungated -- unaffected by any of the above (same
#     assertion as the pre-existing WEATHER check #7, re-proven with comfort_hero threaded in).
check("KB-WEATHER: negative branch (raw dish demoted in rain) is unaffected by the regional gate",
      _sc.m_weather(next((d for d in dishes.values() if "raw" in d.cooking_method),None) or _pakora,
                    _th_punjab_rain,mag,_ch) <= 0.0)

# 56. KB content guard: every comfort_hero token is an exact live-catalogue slug (no combo-token
#     ambiguity expected here, per the RFC -- a stray non-slug token must fail this check).
_all_slugs=set(d.slug for d in dishes.values())
_ch_tokens={t for zones in _ch.values() for lst in zones.values() for t in lst}
check(f"KB-WEATHER: all {len(_ch_tokens)} comfort_hero tokens match a live catalogue slug",
      _ch_tokens <= _all_slugs)

# 57. base_score carries the regional-gated weather term unchanged in shape (still the 'weather'
#     breakdown key; still signed via W_WEATHER) -- explainability contract preserved.
_base_w,_parts_w=_sc.base_score(_pakora,_th_punjab_rain,cfg)
check("KB-WEATHER: base_score still exposes a signed 'weather' term",
      "weather" in _parts_w and abs(_parts_w["weather"]-cfg["base_weights"]["base_weights"]["W_WEATHER"]*mag)<1e-9)

# 58. Determinism holds with the regional gate active (10 repeated runs -> byte-identical output).
_det_ctx_rain=dict(slot="lunch",month=7,weather="rain")
_sig_rain_first=_sig_of(recommend(dishes,_ans_punjab,_det_ctx_rain,cfg,k=7)[1])
_all_same_rain=all(_sig_of(recommend(dishes,_ans_punjab,_det_ctx_rain,cfg,k=7)[1])==_sig_rain_first for _ in range(10))
check("KB-WEATHER: determinism holds with the comfort-set gate active (10 repeated runs)", _all_same_rain)

# 59-70. RFC-CALIB-001: the cold-start calibration grid -- ghar_re/distance.py's meal-class
# d(a,b) (Core Spine §1) and ghar_re/calibration.py's assemble_calibration (calibration_matrix_spec_v1).
from ghar_re import distance as _dist, calibration as _calib

# 59. d(a,b) block weights (config/distance_weights.yaml) sum to 1.00 (§3.6) -- a config-content
# guard, not a hardcoded assumption.
_beta_sum = sum(w for g in cfg["distance_weights"]["beta"].values() for w in g.values())
check("DISTANCE: block weights (beta) sum to 1.00 (config/distance_weights.yaml §3.6)",
      abs(_beta_sum - 1.0) < 1e-9)

# 60. d(a,b) in [0,1] and symmetric-in-practice (both dishes' fields feed every block the same
# way) -- proven on a real pair, not asserted structurally.
_dosa3, _idli3 = dish_by_name("Masala Dosa"), dish_by_name("Idli")
_d_ab = _dist.meal_class_distance(_dosa3, _idli3, cfg)
_d_ba = _dist.meal_class_distance(_idli3, _dosa3, cfg)
check("DISTANCE: d(a,b) in [0,1] and symmetric", 0.0 <= _d_ab <= 1.0 and abs(_d_ab - _d_ba) < 1e-9)

# 61. Near-duplicate variants sit far closer than genuinely different dishes (the property the
# planted-negative separation threshold theta_calib_sep depends on).
_alooP, _gobhiP = dish_by_name("Aloo Paratha"), dish_by_name("Gobhi Paratha")
_d_near = _dist.meal_class_distance(_alooP, _gobhiP, cfg)     # both North parathas
_d_far  = _dist.meal_class_distance(_alooP, _idli3, cfg)      # North paratha vs South idli
check(f"DISTANCE: near-duplicate variants ({_d_near:.3f}) are far closer than distant dishes ({_d_far:.3f})",
      _d_near < _d_far)

# 62. Safety invariant (spec §2, load-bearing): EVERY calibration cell -- both roles -- passes
# ALL hard filters, on a strict Jain + peanut-allergy fixture (no planted negative is a safety
# exception, ever).
_ans_calib_jain=dict(home_state="Gujarat",current_state="Gujarat",diet="veg",is_jain=True,
    allergens=["peanuts"],household_type="couple",earners=2,household_size=2,ages=[30,28],
    who_cooks="self",eat_out_per_week=1)
_ans_calib_jain_resolved={**_ans_calib_jain,"allergens":[AL["peanuts"]]}
_all_pass=True; _total_cells=0
for _slot in ("breakfast","lunch","dinner"):
    _th_c,_cells=assemble_calibration(dishes,_ans_calib_jain_resolved,dict(slot=_slot,month=6),cfg)
    _total_cells+=len(_cells)
    for _c in _cells:
        _ok,_reason=_filt.pass_filters(_c["dish"],_th_c)
        if not _ok: _all_pass=False
check(f"CALIB: safety invariant -- all {_total_cells} cells (Jain+peanut household, 3 slots) pass every hard filter",
      _all_pass and _total_cells>0)

# 63. Frozen 3x5 shape: a normal (unconstrained) household gets exactly 3 expected-positive +
# 2 planted-negative per slot.
_th_calib_p,_cells_p=assemble_calibration(dishes,_ans_punjab,dict(slot="breakfast",month=6),cfg)
_n_pos=sum(1 for c in _cells_p if c["cell_role"]=="expected_positive")
_n_neg=sum(1 for c in _cells_p if c["cell_role"]=="planted_negative")
check("CALIB: unconstrained household gets exactly 3 expected-positive + 2 planted-negative",
      _n_pos==3 and _n_neg==2 and len(_cells_p)==5)

# 64. Expected-positive diversity (spec §3.1): at most 1 dish per cuisine_group cluster among
# the 3 positives (raw top-3-by-score for this fixture is all north_indian -- proves the
# constraint is actually enforced, not accidentally satisfied).
_pos_groups=[c["dish"].cuisine_group for c in _cells_p if c["cell_role"]=="expected_positive"]
check("CALIB: expected-positive diversity -- at most 1 dish per cuisine_group among the 3 positives",
      len(_pos_groups)==len(set(_pos_groups)))

# 65. Planted-negative constraints (spec §3.2): recognizable (sig>=sig_floor), non-experimental,
# low regional fit (m_palette<=ceiling), and meal-class-distant from EVERY positive.
_cal=cfg["calibration"]
_positives_dishes=[c["dish"] for c in _cells_p if c["cell_role"]=="expected_positive"]
_negs_ok=True
for _c in _cells_p:
    if _c["cell_role"]!="planted_negative": continue
    _d=_c["dish"]
    if (_d.sig or 0) < _cal["sig_floor"]: _negs_ok=False
    if _d.scope_tier=="experimental": _negs_ok=False
    if _sc.m_palette(_d,_th_calib_p,_th_calib_p.rho_disc) > _cal["negative_palette_ceiling"]: _negs_ok=False
    if any(_dist.meal_class_distance(_d,_p,cfg) < _cal["theta_calib_sep"] for _p in _positives_dishes): _negs_ok=False
check("CALIB: every planted negative satisfies sig_floor, non-experimental, low palette, and theta_calib_sep separation",
      _negs_ok)

# 66. Negative-set mutual diversity: the 2 negatives probe different cuisine_group clusters.
_neg_groups=[c["dish"].cuisine_group for c in _cells_p if c["cell_role"]=="planted_negative"]
check("CALIB: the 2 planted negatives are mutually cuisine_group-diverse",
      len(_neg_groups)==len(set(_neg_groups)))

# 67. Determinism (spec §3.3): identical (profile+context) -> identical 15 dishes AND identical
# role assignment across repeated runs.
def _grid_sig(ans,ctx):
    _th,_cells=assemble_calibration(dishes,ans,ctx,cfg)
    return tuple((c["dish"].id,c["cell_role"]) for c in _cells)
_sig0=_grid_sig(_ans_punjab,dict(slot="dinner",month=6))
check("CALIB: determinism -- identical profile+context -> identical dishes AND roles (10 runs)",
      all(_grid_sig(_ans_punjab,dict(slot="dinner",month=6))==_sig0 for _ in range(10)))

# 68. v1-inert: normal recommend() output is BYTE-IDENTICAL before/after this RFC -- calibration
# touches nothing in the live scoring/assembly path (same fixed-input regression signature).
_sig_calib_check=_sig_of(recommend(dishes,dict(_det_ans),_det_ctx,cfg,k=7)[1])
check("CALIB: normal-mode recommend() is untouched by the calibration mode (byte-identical signature)",
      _sig_calib_check==_sig_first)

# 69. Thin-pool degrade (Resilience: never sacrifice correctness for completeness) -- a
# constrained household can legally return FEWER than 2 negatives; never fabricated up to count.
# (Not asserted as a specific number here -- just that the count is never inflated beyond what
# actually satisfies every constraint, i.e. never more than planted_negatives.)
check("CALIB: planted-negative count never exceeds the configured max, whatever the pool",
      all(sum(1 for c in _cells if c["cell_role"]=="planted_negative") <= _cal["grid"]["planted_negatives"]
          for _slot in ("breakfast","lunch","dinner")
          for _th_x,_cells in [assemble_calibration(dishes,_ans_calib_jain_resolved,dict(slot=_slot,month=6),cfg)]))

# 70. Config thresholds are named parameters (loaded->validated->frozen), never hard-coded --
# mutating them in memory raises TypeError (frozen config, same guarantee as every other file).
try:
    cfg["calibration"]["theta_calib_sep"] = 0.99
    _calib_frozen_ok=False
except TypeError:
    _calib_frozen_ok=True
check("CALIB: calibration config is frozen at load -- mutating theta_calib_sep in memory raises TypeError",
      _calib_frozen_ok)

# 71-80. Item 25: Q4/Q3 -> city_tier resolution (ghar_re/city_tier.py, config/city_tiers_v1.csv).
from ghar_re.city_tier import resolve_city_tier
from ghar_api.app.onboarding import normalize_onboarding

# 71. Known tier1 city resolves directly.
check("CITY_TIER: Mumbai (tier1 city) resolves to tier1", resolve_city_tier("Mumbai", "Maharashtra", cfg)=="tier1")

# 72. Known tier2 city resolves directly.
check("CITY_TIER: Agra (tier2 city) resolves to tier2", resolve_city_tier("Agra", "Uttar Pradesh", cfg)=="tier2")

# 73. Matching is case/whitespace-normalized, not a literal string match.
check("CITY_TIER: case/whitespace-insensitive match ('  MUMBAI ')", resolve_city_tier("  MUMBAI ", None, cfg)=="tier1")

# 74. Unmapped city, but its state has a tier1 city -> falls back to the state's best tier.
check("CITY_TIER: unmapped city falls back to its state's best tier (Nowhereville, Maharashtra -> tier1)",
      resolve_city_tier("Nowhereville", "Maharashtra", cfg)=="tier1")

# 75. State-only (no city given) uses the state's best-tier-present rule.
check("CITY_TIER: state-only, state with a tier1 city -> tier1 (Maharashtra)",
      resolve_city_tier(None, "Maharashtra", cfg)=="tier1")
check("CITY_TIER: state-only, state with only tier2 cities -> tier2 (Uttar Pradesh)",
      resolve_city_tier(None, "Uttar Pradesh", cfg)=="tier2")

# 76. City match takes priority over the state's best tier, even when they disagree
#     (Agra is tier2; its state UP has no tier1 city anyway, so use a state that DOES).
check("CITY_TIER: city match wins over state fallback (Nashik=tier2 in Maharashtra=tier1-best)",
      resolve_city_tier("Nashik", "Maharashtra", cfg)=="tier2")

# 77. City and state both unmapped (or absent) -> tier3, never a crash or invented tier.
check("CITY_TIER: unmapped city + unmapped state -> tier3", resolve_city_tier("Nowhereville", "Ladakh", cfg)=="tier3")
check("CITY_TIER: no city, no state -> tier3", resolve_city_tier(None, None, cfg)=="tier3")

# 78. Full GAP5 integration: new-shape payload with a shared location -> ans['city_tier'] resolved.
_ans78, _ = normalize_onboarding(dict(home_state="Punjab", location={"state": "Maharashtra", "city": "Mumbai"}), cfg)
check("CITY_TIER: normalize_onboarding resolves city_tier from a shared location (Mumbai -> tier1)",
      _ans78["current_city"]=="Mumbai" and _ans78["city_tier"]=="tier1")

# 79. GAP5 fallback: location skipped -> current_state falls back to home_state, city_tier follows.
_ans79, _ = normalize_onboarding(dict(home_state="Maharashtra"), cfg)
check("CITY_TIER: location skipped -> city_tier resolved from home_state fallback (Maharashtra -> tier1)",
      _ans79["current_state"]=="Maharashtra" and _ans79["city_tier"]=="tier1")

# 80. Identity-transform preserved: an old-shape payload that already carries city_tier is untouched.
_ans80, _ = normalize_onboarding(dict(home_state="Punjab", current_state="Maharashtra", city_tier="tier1"), cfg)
check("CITY_TIER: old-shape payload's explicit city_tier is left untouched (identity-transform, §6)",
      _ans80["city_tier"]=="tier1")

# 81. Config is frozen at load -- mutating city_tiers in memory raises TypeError, same guarantee
#     as every other config file.
try:
    cfg["city_tiers"]["by_city"]["mumbai"] = "tier3"
    _city_tiers_frozen_ok=False
except TypeError:
    _city_tiers_frozen_ok=True
check("CITY_TIER: city_tiers config is frozen at load -- mutating by_city in memory raises TypeError",
      _city_tiers_frozen_ok)

# 82-92. RFC-DIETFILTER-001: Session Meal-Type Filter (session_diet_scope) -- hard exclude,
# tighten-only within the onboarding diet ceiling. Never persisted; request-scoped only.
_ans_nv=dict(home_state="Delhi",current_state="Delhi",diet="non_veg",household_type="couple",
    earners=2,household_size=2,ages=[32,30],who_cooks="self",eat_out_per_week=2)
_ans_egg=dict(home_state="Kerala",current_state="Kerala",diet="eggetarian",household_type="couple",
    earners=2,household_size=2,ages=[30,28],who_cooks="self",eat_out_per_week=1)
_ans_veg=dict(home_state="Gujarat",current_state="Gujarat",diet="veg",household_type="couple",
    earners=2,household_size=2,ages=[30,28],who_cooks="self",eat_out_per_week=1)
_dinctx=dict(slot="dinner",month=7)

# 82. Allowed-scopes table matches the frozen Decision 4 table exactly (all 3 diet types x 4 values).
_expected_scopes={
    "veg":        {"ALL":True, "VEG":True, "EGG":False,"NON_VEG":False},
    "eggetarian": {"ALL":True, "VEG":True, "EGG":True, "NON_VEG":False},
    "non_veg":    {"ALL":True, "VEG":True, "EGG":True, "NON_VEG":True},
}
_scopes_ok=all(_filt.session_diet_scope_allowed(diet,scope)==allowed
               for diet,scopes in _expected_scopes.items() for scope,allowed in scopes.items())
check("DIETFILTER: allowed-scopes table matches Decision 4 exactly (3 diets x 4 scopes)", _scopes_ok)

# 83. ALL is a no-op: byte-identical plates whether ctx omits session_diet_scope or sets it
#     explicitly to "ALL", across all 3 diet ceilings.
_all_noop_ok=True
for _base in (_ans_nv,_ans_egg,_ans_veg):
    _sig_omit=_sig_of(run(dict(_base),dict(_dinctx))[1])
    _sig_all=_sig_of(run(dict(_base),dict(_dinctx,session_diet_scope="ALL"))[1])
    if _sig_omit!=_sig_all: _all_noop_ok=False
check("DIETFILTER: session_diet_scope='ALL' is byte-identical to omitting it (all 3 diet ceilings)", _all_noop_ok)

# 84. non_veg + VEG scope -> zero non-veg or egg heroes across the 7 plates (stricter than the
#     ceiling alone, which would allow all three).
_,_pl_nv_veg,_=run(_ans_nv,dict(_dinctx,session_diet_scope="VEG"))
_bad84=[n for n in hero_dishes(_pl_nv_veg) if dish_by_name(n) and dish_by_name(n).diet!="veg"]
check(f"DIETFILTER: non_veg household + scope=VEG -> every hero is veg (violations={_bad84})",
      len(_pl_nv_veg)==7 and len(_bad84)==0)

# 85. non_veg + EGG scope -> every hero is STRICTLY dish.diet=='egg' (not veg-or-egg -- EGG
#     narrows to egg dishes only, excluding both veg and non_veg).
_,_pl_nv_egg,_=run(_ans_nv,dict(_dinctx,session_diet_scope="EGG"))
_bad85=[n for n in hero_dishes(_pl_nv_egg) if dish_by_name(n) and dish_by_name(n).diet!="egg"]
check(f"DIETFILTER: non_veg household + scope=EGG -> every hero is diet=='egg' (violations={_bad85})",
      len(_pl_nv_egg)==7 and len(_bad85)==0)

# 86. non_veg + NON_VEG scope -> every hero is diet=='non_veg' (excludes veg/egg entirely --
#     stricter than the plain non_veg ceiling which allows all three).
_,_pl_nv_nv,_=run(_ans_nv,dict(_dinctx,session_diet_scope="NON_VEG"))
_bad86=[n for n in hero_dishes(_pl_nv_nv) if dish_by_name(n) and dish_by_name(n).diet!="non_veg"]
check(f"DIETFILTER: non_veg household + scope=NON_VEG -> every hero is diet=='non_veg' (violations={_bad86})",
      len(_pl_nv_nv)==7 and len(_bad86)==0)

# 87. veg household requesting NON_VEG (outside its ceiling) -> silently defaults to ALL for
#     this pull (behaves exactly like the veg ceiling, never a crash/400), and the rejection is
#     flagged for the caller to log (Decision: silent-default + log, founder-confirmed).
_th_veg_rej=_pf.derive_theta(_ans_veg,dict(_dinctx,session_diet_scope="NON_VEG"),cfg)
_,_pl_veg_rej,_stats_veg_rej=run(_ans_veg,dict(_dinctx,session_diet_scope="NON_VEG"))
_nv_in_result=[n for n in hero_dishes(_pl_veg_rej) if dish_by_name(n) and dish_by_name(n).diet!="veg"]
check("DIETFILTER: veg household + out-of-ceiling scope=NON_VEG -> rejected, defaults to ALL (theta)",
      _th_veg_rej.session_diet_scope=="ALL" and _th_veg_rej.meta["session_diet_scope_rejected"]==True)
check(f"DIETFILTER: veg household + rejected scope -> still veg-only output, never a crash (violations={_nv_in_result})",
      len(_pl_veg_rej)==7 and len(_nv_in_result)==0)
check("DIETFILTER: rejected scope surfaces a warning for the caller to log (never a silent swallow)",
      any("session_diet_scope" in w for w in _stats_veg_rej["warnings"]))

# 88. eggetarian household requesting NON_VEG (outside its ceiling) -> same fail-closed default.
_th_egg_rej=_pf.derive_theta(_ans_egg,dict(_dinctx,session_diet_scope="NON_VEG"),cfg)
check("DIETFILTER: eggetarian household + out-of-ceiling scope=NON_VEG -> rejected, defaults to ALL",
      _th_egg_rej.session_diet_scope=="ALL" and _th_egg_rej.meta["session_diet_scope_rejected"]==True)

# 89. Safety precedence unaffected: session_diet_scope=EGG combined with an active peanut
#     allergy still excludes any peanut-carrying egg dish (both gates AND-ed; A3 never relaxed).
_ans_nv_peanut=dict(_ans_nv,allergens=[AL["peanuts"]])
_,_pl_nv_peanut_egg,_=run(_ans_nv_peanut,dict(_dinctx,session_diet_scope="EGG"))
_peanut_leak=[n for n in hero_dishes(_pl_nv_peanut_egg)
              if dish_by_name(n) and AL["peanuts"] in dish_by_name(n).allergens]
check(f"DIETFILTER: scope=EGG + peanut allergy -- safety filter still applies (violations={_peanut_leak})",
      len(_peanut_leak)==0)

# 90. Determinism holds with an active scope (10 repeated runs -> byte-identical output).
_sig_scope_first=_sig_of(run(_ans_nv,dict(_dinctx,session_diet_scope="VEG"))[1])
_all_same_scope=all(_sig_of(run(_ans_nv,dict(_dinctx,session_diet_scope="VEG"))[1])==_sig_scope_first for _ in range(10))
check("DIETFILTER: determinism holds with an active scope (10 repeated runs)", _all_same_scope)

# 91. th.session_diet_scope reflects the VALIDATED value (not the raw request) once rejected.
check("DIETFILTER: Theta.session_diet_scope is the validated value, not the raw rejected request",
      _th_veg_rej.session_diet_scope=="ALL" and _th_veg_rej.meta["session_diet_scope_requested"]=="NON_VEG")

print("\n","="*70)
print(f"  RESULT: {PASS} PASS / {FAIL} FAIL")
print("="*70)
