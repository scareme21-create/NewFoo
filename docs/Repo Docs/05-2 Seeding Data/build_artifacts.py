import psycopg2, json, math, uuid
from collections import defaultdict
conn=psycopg2.connect(host="/tmp",port=5433,dbname="ghar_seed",user="postgres"); conn.autocommit=False
cur=conn.cursor()

# ---------- catalogue_version ----------
cur.execute("select count(*) from dish"); N=cur.fetchone()[0]
cur.execute("select count(*) from ingredient"); NI=cur.fetchone()[0]
CV=1
cur.execute("""insert into catalogue_version(version,dish_count,ingredient_count,idf_computed_at,note)
               values(%s,%s,%s,now(),%s) on conflict (version) do nothing""",(CV,N,NI,"seed build"))

# ---------- IDF over dish_ingredient ----------
cur.execute("select ingredient_id, count(distinct dish_id) from dish_ingredient group by ingredient_id")
df={iid:c for iid,c in cur.fetchall()}
idf={iid: math.log((N+1)/(c+1))+1 for iid,c in df.items()}

# ---------- allergens_cache (SAFETY): dish -> union of direct+hidden allergens of its ingredients ----------
cur.execute("""select di.dish_id, ia.allergen_id
               from dish_ingredient di join ingredient_allergen ia on ia.ingredient_id=di.ingredient_id""")
dish_all=defaultdict(set)
for did,aid in cur.fetchall(): dish_all[did].add(aid)
cur.execute("select id from dish")
for (did,) in cur.fetchall():
    arr=list(dish_all.get(did,set()))
    cur.execute("update dish set allergens_cache=%s::uuid[] where id=%s",(arr,did))

# ---------- materialized phi (feature vector) ----------
# faithful-to-spec structure: scalar normalizations + multi-hot groups + IDF-weighted ingredient vector
cur.execute("""select id,spice_level,sweetness,heaviness,calories,total_mins,difficulty,
                      primary_taste,texture,richness,mouthfeel,aroma_profile,serving_temp,
                      cooking_method,fermentation,weather_affinity,hero_role,course_primary,
                      dish_category,derived_diet from dish""")
cols=[c.name for c in cur.description]; rows=cur.fetchall()
# ingredient lists per dish
cur.execute("select dish_id, ingredient_id from dish_ingredient")
di=defaultdict(list)
for did,iid in cur.fetchall(): di[did].append(iid)

def sc(v,lo,hi):
    if v is None: return None
    return max(0.0,min(1.0,(float(v)-lo)/(hi-lo)))
therm={"frozen":0.0,"chilled":0.2,"room":0.5,"warm":0.75,"hot":1.0}
ferm={"none":0.0,"light":0.33,"medium":0.66,"heavy":1.0}
diffmap={"easy":0.0,"medium":0.5,"hard":1.0}
def multihot(v):
    if not v: return []
    return sorted({t.strip() for t in str(v).replace(";",",").split(",") if t.strip()})

built=0
for r in rows:
    rec=dict(zip(cols,r)); did=rec["id"]
    vector={
      "sensory":{
        "taste_intensity":{"spice":sc(rec["spice_level"],1,4),"sweet":sc(rec["sweetness"],0,3)},
        "TA":multihot(rec["primary_taste"]),"TX":multihot(rec["texture"]),
        "RI":multihot(rec["richness"]),"MF":multihot(rec["mouthfeel"]),
        "AR":multihot(rec["aroma_profile"]),
        "TH":therm.get(str(rec["serving_temp"]).lower()) if rec["serving_temp"] else None},
      "preparation":{"CM":multihot(rec["cooking_method"]),
        "effort":{"time":sc(rec["total_mins"],0,60),
                  "difficulty":diffmap.get(str(rec["difficulty"]).lower())},
        "FM":ferm.get(str(rec["fermentation"]).lower()) if rec["fermentation"] else 0.0},
      "nutrition":{"heaviness":sc(rec["heaviness"],1,3),"calories":sc(rec["calories"],30,800)},
      "structure":{"hero_role":rec["hero_role"],"course":rec["course_primary"],
        "DC":multihot(rec["dish_category"]),"diet":rec["derived_diet"]},
      "identity":{"WE":multihot(rec["weather_affinity"])}
    }
    ing_idf={iid:round(idf.get(iid,1.0),4) for iid in di.get(did,[])}
    cur.execute("""insert into dish_feature_vector(dish_id,catalogue_version,idf_version,vector,ingredient_idf,built_at)
                   values(%s,%s,%s,%s,%s,now())
                   on conflict (dish_id) do update set vector=excluded.vector,
                     ingredient_idf=excluded.ingredient_idf, catalogue_version=excluded.catalogue_version,
                     idf_version=excluded.idf_version, built_at=now()""",
        (did,CV,CV,json.dumps(vector),json.dumps(ing_idf)))
    built+=1

conn.commit()
print(f"catalogue_version={CV} dishes={N} ingredients={NI}")
print(f"allergens_cache populated; phi vectors built={built}")
# quick IDF sanity: show a few high/low IDF ingredients
cur.execute("""select i.name, count(distinct di.dish_id) dfc from ingredient i
               join dish_ingredient di on di.ingredient_id=i.id group by i.name order by dfc desc limit 3""")
print("most common ingredients (low IDF):",[f"{n}({c})" for n,c in cur.fetchall()])
cur.close(); conn.close()
