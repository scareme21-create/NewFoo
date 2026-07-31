import pandas as pd, os, json, re, uuid
import psycopg2
from psycopg2.extras import execute_values

proj="/Users/projects/Desktop/Ghar/Repo/Docs/05-2 Seeding Data/Data"
def rd(f): return pd.read_csv(os.path.join(proj,f))

conn=psycopg2.connect(os.environ["GHAR_DB_URL"])
conn.autocommit=False
cur=conn.cursor()

# ---- ingredient normalization aliases (the 4 known) -> canonical ----
ALIAS={"basmati_rice":"rice_basmati","coriander_seeds":"coriander_powder","cumin_powder":"cumin_seeds"}
# mixed_vegetables has no single canonical -> added as its own ingredient below (KB E1 expansion deferred)

# ---------- 1. cuisine_groups ----------
cg=rd("cuisine_groups_v4.csv")
cg_ids={}
for _,r in cg.iterrows():
    cid=str(uuid.uuid4()); cg_ids[r["name"]]=cid
    cur.execute("""insert into cuisine_group(id,slug,name,display_name,display_order,description,is_active)
                   values(%s,%s,%s,%s,%s,%s,%s)""",
        (cid,r["name"],r["name"],r["display_name"],int(r["display_order"]),
         r.get("description"), r["is_active"]=="Y"))

# ---------- 2. cuisines ----------
cu=rd("cuisines_v4.csv")
cu_ids={}
# first pass insert without parent, second pass set parent
for _,r in cu.iterrows():
    cid=str(uuid.uuid4()); cu_ids[r["name"]]=cid
    grp=cg_ids.get(r["cuisine_group"])
    cur.execute("""insert into cuisine(id,slug,name,display_name,cuisine_group_id,state_origin,description,tier,is_user_facing,is_active)
                   values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (cid,r["name"],r["name"],r["display_name"],grp,r.get("state_origin"),
         r.get("description"),r.get("tier"),str(r.get("is_user_facing"))=="Y",str(r.get("is_active"))=="Y"))
for _,r in cu.iterrows():
    if pd.notna(r.get("parent_cuisine")) and r["parent_cuisine"] in cu_ids:
        cur.execute("update cuisine set parent_cuisine_id=%s where id=%s",
                    (cu_ids[r["parent_cuisine"]], cu_ids[r["name"]]))

# ---------- 3. tags ----------
tg=rd("tags_v4.csv"); 
for _,r in tg.iterrows():
    cur.execute("""insert into tag(slug,category,value,display_value,tier,is_user_facing,description,is_active)
                   values(%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing""",
        (f'{r["category"]}:{r["value"]}',r["category"],r["value"],r.get("display_value"),
         r.get("tier"),str(r.get("is_user_facing"))=="Y",r.get("description"),True))

# ---------- 4. allergens (from ingredient allergen_type vocabulary) ----------
ing=rd("ingredients_v5.csv")
allergen_vocab=sorted(set(ing["allergen_type"].dropna().unique()))
al_ids={}
for a in allergen_vocab:
    cur.execute("select id from allergen where slug=%s",(a,))
    row=cur.fetchone()
    if row:
        al_ids[a]=row[0]
    else:
        aid=str(uuid.uuid4()); al_ids[a]=aid
        cur.execute("insert into allergen(id,slug,display_name) values(%s,%s,%s)",
                    (aid,a,a.replace("_"," ").title()))

# ---------- 5. ingredients ----------
ing_ids={}
for _,r in ing.iterrows():
    iid=str(uuid.uuid4()); ing_ids[r["name"]]=iid
    cur.execute("""insert into ingredient(id,slug,name,display_name,category,diet_type,
                   is_jain_compatible,is_vegan,common_unit,is_common,is_active,description)
                   values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (iid,r["name"],r["name"],r["display_name"],r.get("category"),r.get("diet_type"),
         str(r.get("is_jain_compatible"))=="Y",str(r.get("is_vegan"))=="Y",r.get("common_unit"),
         str(r.get("is_common"))=="Y",str(r.get("is_active"))=="Y",r.get("description")))
    # ingredient_allergen (direct)
    if str(r.get("is_allergen"))=="Y" and pd.notna(r.get("allergen_type")):
        for a in str(r["allergen_type"]).split(";"):
            a=a.strip()
            if a in al_ids:
                cur.execute("""insert into ingredient_allergen(ingredient_id,allergen_id,is_hidden,note)
                               values(%s,%s,%s,%s) on conflict do nothing""",
                            (iid,al_ids[a],False,"direct from ingredients_v5"))
# add mixed_vegetables as its own ingredient (KB expansion to component veg is deferred)
if "mixed_vegetables" not in ing_ids:
    mvid=str(uuid.uuid4()); ing_ids["mixed_vegetables"]=mvid
    cur.execute("""insert into ingredient(id,slug,name,display_name,category,diet_type,is_jain_compatible,is_vegan,is_active,description)
                   values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (mvid,"mixed_vegetables","mixed_vegetables","Mixed Vegetables","vegetable","veg",True,True,True,
         "Placeholder for mixed-veg; KB E1 expansion to component vegetables deferred."))
# apply aliases: map alias token -> existing canonical ingredient id if canonical exists
for alias,canon in ALIAS.items():
    if canon in ing_ids:
        ing_ids[alias]=ing_ids[canon]   # alias token resolves to canonical id
    # if canonical absent, alias will simply be unmatched (we'll report)

# ---------- 6. meal_slot ids (already seeded by migration 031) ----------
cur.execute("select slug,id from meal_slot"); slot_ids=dict(cur.fetchall())
SLOT_MAP={"breakfast":"breakfast","lunch":"lunch","dinner":"dinner","snacks":"snack","snack":"snack"}

# tag lookup for dish_tag (by category:value); we tag meal_type + dish_category etc. lightly
cur.execute("select slug,id from tag"); tag_ids=dict(cur.fetchall())

# ---------- 7. dishes + junctions ----------
d=rd("ghar_dishes_catalogue_v1_LOCKED.csv")
def yn(v): return str(v)=="Y"
def arr(v): 
    if pd.isna(v): return None
    return [x.strip() for x in str(v).split(",") if x.strip()]
dish_ids={}
unmatched_ing=set()
for _,r in d.iterrows():
    did=str(uuid.uuid4()); dish_ids[r["Dish Name"]]=did
    slug=re.sub(r'[^a-z0-9]+','-',str(r["Dish Name"]).lower()).strip('-')
    # ensure slug uniqueness
    base=slug; k=1
    while slug in dish_ids.get("__slugs__",set()):
        slug=f"{base}-{k}"; k+=1
    dish_ids.setdefault("__slugs__",set()).add(slug)
    cur.execute("""insert into dish(id,slug,name,short_description,alternate_names,image_folder,
        spice_level,sweetness,heaviness,difficulty,prep_mins,cook_mins,total_mins,calories,serving_size,
        primary_taste,texture,richness,mouthfeel,aroma_profile,fermentation,serving_temp,weather_affinity,
        cooking_method,dish_category,hero_role,course_primary,course_all,scope_tier,
        derived_diet,jain_compatible,vegan,is_active,catalogue_status,source,notes,logic_version)
        values(%s,%s,%s,%s,%s,%s, %s,%s,%s,%s,%s,%s,%s,%s,%s, %s,%s,%s,%s,%s,%s,%s,%s, %s,%s,%s,%s,%s,%s, %s,%s,%s,%s,%s,%s,%s,%s)""",
        (did,slug,r["Dish Name"],r.get("Short Description"),arr(r.get("Alternate Names")),r.get("image_folder"),
         int(r["Spice Level"]) if pd.notna(r["Spice Level"]) else None,
         int(r["Sweetness"]) if pd.notna(r["Sweetness"]) else None,
         int(r["Heaviness"]) if pd.notna(r["Heaviness"]) else None,
         r.get("Difficulty"),
         int(r["Prep Mins"]) if pd.notna(r["Prep Mins"]) else None,
         int(r["Cooks Mins"]) if pd.notna(r["Cooks Mins"]) else None,
         int(r["Total Mins"]) if pd.notna(r["Total Mins"]) else None,
         int(r["Calories"]) if pd.notna(r["Calories"]) else None,
         r.get("Serving Size"),
         r.get("Primary Taste"),r.get("Texture"),r.get("Richness"),r.get("Mouthfeel"),
         r.get("Aroma Profile"),r.get("Fermentation"),r.get("Serving Temp"),r.get("Weather Affinity"),
         r.get("Cooking Method"),r.get("Dish Category"),r.get("hero_role"),r.get("course_primary"),
         arr(r.get("course_all")),r.get("scope_tier"),
         r.get("derived_diet"),yn(r.get("jain_compatible")),yn(r.get("vegan")),
         yn(r.get("Is Active")),r.get("catalogue_status"),r.get("Source"),r.get("Notes"),"seed_v1"))
    # dish_cuisine
    for c in (arr(r.get("Cuisines")) or []):
        if c in cu_ids:
            cur.execute("insert into dish_cuisine(dish_id,cuisine_id,is_primary) values(%s,%s,%s) on conflict do nothing",
                        (did,cu_ids[c], True))
    # dish_meal_slot
    for m in (arr(r.get("Meal Types")) or []):
        s=SLOT_MAP.get(m.strip().lower())
        if s and s in slot_ids:
            cur.execute("insert into dish_meal_slot(dish_id,meal_slot_id) values(%s,%s) on conflict do nothing",
                        (did,slot_ids[s]))
    # dish_ingredient (+ alias application)
    for tok in (arr(r.get("Ingredients")) or []):
        canon_tok=tok
        iid=ing_ids.get(tok)
        if iid is None and tok in ALIAS: iid=ing_ids.get(ALIAS[tok])
        if iid is None:
            unmatched_ing.add(tok); continue
        cur.execute("insert into dish_ingredient(dish_id,ingredient_id,role) values(%s,%s,%s) on conflict do nothing",
                    (did,iid,None))

# ---------- 8. signature scores ----------
sg=rd("sig_scores_v1.csv")
for _,r in sg.iterrows():
    did=dish_ids.get(r["Dish Name"])
    if not did: continue
    cur.execute("""insert into signature_score(dish_id,sig_score,band,evidence_confidence,coverage_confidence,
                   owner,method,review_state,kb_version,last_reviewed)
                   values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) on conflict (dish_id) do nothing""",
        (did,round(float(r["sig_score"]),3),r.get("band"),r.get("evidence_confidence"),
         r.get("coverage_confidence"),r.get("owner"),r.get("method"),
         'reviewed' if str(r.get("evidence_confidence"))=="High" else 'draft',
         r.get("version","kb_v0.2"),str(r.get("last_reviewed"))+"-01" if pd.notna(r.get("last_reviewed")) else None))

# ---------- 9. community priors (KB) ----------
cp=rd("community_priors.csv")
for _,r in cp.iterrows():
    cur.execute("""insert into kb_community_prior(state,zone,diet_lean,default_non_veg_cadence,kb_version)
                   values(%s,%s,%s,%s,%s)""",(r["state"],r["zone"],r["diet_lean"],r["default_non_veg_cadence"],"kb_v0.2"))

# ---------- 10. support_carb_sequence (carbs ARE dishes) ----------
carbs=[("Phulka",1),("Steamed Rice",2),("Tandoori Roti",3),("Aloo Paratha",4)]
# prefer generic names; fall back gracefully
for name,order in carbs:
    did=dish_ids.get(name)
    if did:
        cur.execute("""insert into support_carb_sequence(carb_dish_id,display_order,context_type,is_active)
                       values(%s,%s,%s,%s)""",(did,order,None,True))

# ---------- 11. media_asset (hero image per dish from image_folder) ----------
for name,did in dish_ids.items():
    if name=="__slugs__": continue
for _,r in d.iterrows():
    did=dish_ids[r["Dish Name"]]
    if pd.notna(r.get("image_folder")):
        cur.execute("""insert into media_asset(owner_type,owner_id,cloudinary_public_id,kind,display_order)
                       values(%s,%s,%s,%s,%s)""",('dish',did,f'ghar/dishes/{r["image_folder"]}/hero','hero',0))

conn.commit()
print("SEED COMMIT OK")
print("unmatched ingredient tokens after aliases:", sorted(unmatched_ing))
cur.close(); conn.close()
