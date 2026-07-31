"""Load the seeded catalogue from Postgres into in-memory dishes (once per batch; frozen thereafter)."""
import psycopg2, json
from dataclasses import dataclass, field

@dataclass
class Dish:
    id:str; name:str; slug:str
    spice:int; sweet:int; heaviness:int; calories:int; total_mins:int; difficulty:str
    diet:str; jain:bool; vegan:bool; farali:bool; weaning_safe:bool
    hero_role:str; scope_tier:str; dish_category:str; course_primary:str
    richness:tuple; cooking_method:tuple; primary_taste:tuple; weather_affinity:tuple
    cuisine_group:str; parent_cuisine:str; state_origin:str
    cuisines:tuple; meal_slots:tuple
    allergens:frozenset; ingredient_idf:dict; sig:float
    # Core Spine §1 distance d(a,b) blocks (RFC-CALIB-001): not read by BASE/GAIN/pairing,
    # only by ghar_re/distance.py's meal-class distance.
    texture:tuple; mouthfeel:tuple; aroma_profile:tuple; serving_temp:str; fermentation:str
    course_all:tuple
    base_ingredients:frozenset = field(default_factory=frozenset)

def _ml(v): return tuple(x.strip() for x in str(v).replace(";",",").split(",")) if v else tuple()

def load_catalogue(dsn=dict(host="/tmp",port=5433,dbname="ghar_seed",user="postgres")):
    conn=psycopg2.connect(**dsn); cur=conn.cursor()
    cur.execute("""
      select d.id,d.name,d.slug,d.spice_level,d.sweetness,d.heaviness,d.calories,d.total_mins,d.difficulty,
             d.derived_diet,d.jain_compatible,d.vegan,
             coalesce(d.farali_compatible,false), coalesce(d.weaning_safe,false),
             d.hero_role,d.scope_tier,d.dish_category,d.course_primary,
             d.richness,d.cooking_method,d.primary_taste,d.weather_affinity,
             coalesce(d.allergens_cache,'{}')::text[],
             coalesce(s.sig_score,0.2),
             d.texture,d.mouthfeel,d.aroma_profile,d.serving_temp,d.fermentation,
             coalesce(d.course_all,'{}')::text[]
      from dish d left join signature_score s on s.dish_id=d.id
      where d.is_active=true""")
    rows=cur.fetchall()
    # primary cuisine -> group slug / parent slug / state_origin
    cur.execute("""
      select dc.dish_id, c.slug, cg.slug as group_slug, pc.slug as parent_slug, c.state_origin, dc.is_primary
      from dish_cuisine dc
      join cuisine c on c.id=dc.cuisine_id
      join cuisine_group cg on cg.id=c.cuisine_group_id
      left join cuisine pc on pc.id=c.parent_cuisine_id""")
    cby={}; ident={}
    for did,slug,gslug,pslug,state,isprim in cur.fetchall():
        cby.setdefault(did,[]).append(slug)
        if isprim or did not in ident:
            ident[did]=(gslug,pslug,state)
    cur.execute("select ms.dish_id, sl.slug from dish_meal_slot ms join meal_slot sl on sl.id=ms.meal_slot_id")
    sby={}
    for did,slug in cur.fetchall(): sby.setdefault(did,[]).append(slug)
    cur.execute("select dish_id, ingredient_idf from dish_feature_vector")
    iby={did:(v if isinstance(v,dict) else json.loads(v)) for did,v in cur.fetchall()}
    dishes={}
    for r in rows:
        (did,name,slug,spice,sweet,heavy,cal,tmin,diff,diet,jain,vegan,farali,wean,
         hero,scope,dc,course,rich,cm,pt,we,allerg,sig,
         texture,mouthfeel,aroma,servtemp,ferment,course_all)=r
        idf=iby.get(did,{})
        base={iid for iid,v in idf.items() if 2.0 <= v <= 5.0}
        gslug,pslug,state=ident.get(did,(None,None,None))
        dishes[did]=Dish(did,name,slug,spice,sweet,heavy,cal,tmin,diff,diet,bool(jain),bool(vegan),
            bool(farali),bool(wean),hero,scope,dc,course,_ml(rich),_ml(cm),_ml(pt),_ml(we),
            gslug,pslug,state,tuple(cby.get(did,[])),tuple(sby.get(did,[])),
            frozenset(allerg),idf,float(sig),
            _ml(texture),_ml(mouthfeel),_ml(aroma),(servtemp or ""),(ferment or ""),tuple(course_all or []),
            frozenset(base))
    cur.close(); conn.close()
    return dishes
