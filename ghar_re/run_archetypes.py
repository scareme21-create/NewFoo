from ghar_re import load_config, load_catalogue, recommend
import os
try:
    from dotenv import load_dotenv; load_dotenv("ghar_settings.txt")
except Exception: pass
# DATA SOURCE: use the configured Supabase DSN + ./config when present; else fall back to the
# original local seed (/tmp:5433) — same fallback validate.py uses.
_DSN = os.environ.get("SUPABASE_DB_URL")

cfg=load_config(os.environ.get("GHAR_CONFIG_DIR") or ("./config" if _DSN else None))
print("config frozen. versions:",dict(cfg["_stamp"]))
dishes=load_catalogue({"dsn": _DSN}) if _DSN else load_catalogue()
print(f"catalogue loaded: {len(dishes)} dishes\n")

ARCH=[
 ("Punjabi veg couple, Mumbai, dinner, awesome_taste",
  dict(home_state="Punjab",current_state="Maharashtra",current_city="Mumbai",city_tier="tier1",
       diet="veg",household_type="couple",earners=2,household_size=2,ages=[31,29],
       who_cooks="self",eat_out_per_week=2,objective="awesome_taste"),
  dict(slot="dinner",month=7,weather="none",weekend=False)),
 ("Tamil non-veg family, Chennai, lunch, healthy_living",
  dict(home_state="Tamil Nadu",current_state="Tamil Nadu",current_city="Chennai",city_tier="tier1",
       diet="non_veg",household_type="couple_kids",earners=2,household_size=4,ages=[38,36,8,5],
       who_cooks="family",eat_out_per_week=1,objective="healthy_living"),
  dict(slot="lunch",month=7,weather="rain",weekend=False)),
 ("Gujarati JAIN, Ahmedabad, lunch, awesome_taste",
  dict(home_state="Gujarat",current_state="Gujarat",current_city="Ahmedabad",city_tier="tier1",
       diet="veg",is_jain=True,household_type="joint",earners=1,household_size=6,ages=[60,58,34,32,10,7],
       who_cooks="family",eat_out_per_week=0,objective="awesome_taste"),
  dict(slot="lunch",month=1,weather="cold",weekend=False)),
 ("Peanut-ALLERGIC veg single, Bengaluru, dinner, into_fitness",
  dict(home_state="Karnataka",current_state="Karnataka",current_city="Bengaluru",city_tier="tier1",
       diet="veg",allergens=["peanuts"],household_type="single",earners=1,household_size=1,ages=[27],
       who_cooks="self",eat_out_per_week=3,objective="into_fitness"),
  dict(slot="dinner",month=4,weather="hot",weekend=False)),
 ("Non-veg, FASTING mode ON (Navratri), dinner",
  dict(home_state="UP",current_state="Delhi",current_city="Delhi-NCR",city_tier="tier1",
       diet="non_veg",household_type="couple",earners=2,household_size=2,ages=[40,38],
       who_cooks="self",eat_out_per_week=2,objective="awesome_taste"),
  dict(slot="dinner",month=10,weather="none",modes=["fasting"])),
]

# resolve allergen slug -> id for the allergic archetype
import psycopg2
c=(psycopg2.connect(_DSN) if _DSN else
   psycopg2.connect(host="/tmp",port=5433,dbname="ghar_seed",user="postgres")).cursor()
c.execute("select slug,id::text from allergen"); AL=dict(c.fetchall())

for title,ans,ctx in ARCH:
    if "allergens" in ans: ans["allergens"]=[AL[a] for a in ans["allergens"] if a in AL]
    th,plates,stats=recommend(dishes,ans,ctx,cfg,k=7)
    print("="*78); print(title.upper()); print("="*78)
    print(f"  theta: blend={th.blend} income={th.income_band}({th.income_conf}) route={th.time_route} "
          f"effort_ceil={th.effort_ceiling} advent={th.adventurousness} rho_disc={th.rho_disc} "
          f"spice_ceil={th.spice_ceiling}")
    print(f"  filter: eligible={stats['eligible']} filtered_out={stats['filtered_out']} "
          f"pools={stats['pools']} candidate_plates={stats['candidate_plates']}")
    for p in plates:
        carb=f"  +{p['support_carb']}" if p['support_carb'] else ""
        print(f"   {p['rank']}. [{p['plate_type']:>10}] {' + '.join(p['heroes'])}{carb}   (score {p['plate_score']})")
    print()
