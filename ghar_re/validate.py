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

print("\n","="*70)
print(f"  RESULT: {PASS} PASS / {FAIL} FAIL")
print("="*70)
