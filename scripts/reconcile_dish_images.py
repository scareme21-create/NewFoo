#!/usr/bin/env python3
"""
Reconcile ACTUAL Cloudinary hero images to dishes and backfill
media_asset.cloudinary_public_id + url.

WHY: the seed (seed_ghar.py) wrote a *naming convention* `ghar/dishes/<slug>/hero` into
all 810 media_asset rows but never uploaded images or recorded real public_ids. The real
uploads use a different scheme with a random suffix, so the seeded ids were 404s. This
script pulls the truth from Cloudinary and corrects the rows. Idempotent — safe to re-run
when new dishes/images are added (it only UPDATEs matched hero rows). See PKB D-009.

FIRST RUN (2026-07-28): 810/810 active dishes matched; 5 needed the ALIAS map below
(spelling/punctuation variants); `hyderabadi_biryani_veg -> veg_biryani` was a best-guess,
founder-CONFIRMED 2026-07-31 as the permanent mapping (no dedicated Hyderabadi-veg photo
exists or is planned; the generic veg_biryani hero stands in for it). See PKB D-009.
348 Cloudinary hero images belong to dishes not in the active catalogue (left untouched).

Real uploads look like:  veg_spring_roll_indian_hero_01_qle8ab
  = <snake_case Dish Name>_hero_<NN>_<random>   (possibly under a folder prefix)

Reads creds from env (never hard-coded / committed):
  CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, CLOUDINARY_API_SECRET
  SUPABASE_DB_URL

Usage:
  DRY RUN (default): prints matched / unmatched report, writes nothing.
  APPLY:             pass --apply to UPDATE media_asset.

  export CLOUDINARY_CLOUD_NAME=dylo8xspn CLOUDINARY_API_KEY=... CLOUDINARY_API_SECRET=...
  export SUPABASE_DB_URL=...
  .venv/bin/python reconcile_images.py            # dry run
  .venv/bin/python reconcile_images.py --apply    # write
"""
import os, re, sys, json, base64
import psycopg2
import httpx  # in .venv; bundles certifi (framework python lacks CA certs)

# Load the gitignored settings file so creds don't have to be exported by hand.
# Run from Code/:  .venv/bin/python scripts/reconcile_dish_images.py [--apply]
try:
    from dotenv import load_dotenv
    load_dotenv("ghar_settings.txt")
except Exception:
    pass

CLOUD = os.environ["CLOUDINARY_CLOUD_NAME"]
KEY = os.environ["CLOUDINARY_API_KEY"]
SECRET = os.environ["CLOUDINARY_API_SECRET"]
DSN = os.environ["SUPABASE_DB_URL"]
APPLY = "--apply" in sys.argv

# trailing "_hero_<digits>_<alnum>" / "_hero_<digits>" / "_hero" — tolerant of variants
HERO_SUFFIX = re.compile(r"_hero(?:_\d+)?(?:_[a-z0-9]+)?$", re.I)

# Explicit aliases for the 5 dishes whose upload token differs from the snake_cased name
# (spelling/punctuation variants; verified by hand against the Cloudinary listing). Maps
# dish-name-token -> image-name-token.
ALIAS = {
    "parotta_kerala_tamil": "parotta_keralatamil",
    "thalipeeth_multi_grain": "thalipeeth_multigrain",
    "kadai_paneer": "kadhai_paneer",
    "chaas": "chaas_buttermilk",
    # Founder-confirmed 2026-07-31 (was a best-guess): no dedicated Hyderabadi-veg photo
    # exists; the generic veg_biryani hero is the permanent stand-in, not a placeholder to fix.
    "hyderabadi_biryani_veg": "veg_biryani",
}


def norm(s: str) -> str:
    """Lowercase, collapse any non-alphanumeric run to a single underscore, trim."""
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def dish_token_from_public_id(public_id: str) -> str:
    base = public_id.rsplit("/", 1)[-1]          # drop any folder prefix
    base = HERO_SUFFIX.sub("", base)             # drop _hero_NN_random tail
    return norm(base)


def list_cloudinary_images():
    """Page through Admin API resources (type=upload, image). Returns list of public_ids."""
    ids, cursor = [], None
    url = f"https://api.cloudinary.com/v1_1/{CLOUD}/resources/image"
    with httpx.Client(auth=(KEY, SECRET), timeout=30) as client:
        while True:
            q = {"max_results": 500, "type": "upload"}
            if cursor:
                q["next_cursor"] = cursor
            r = client.get(url, params=q)
            r.raise_for_status()
            data = r.json()
            ids += [res["public_id"] for res in data.get("resources", [])]
            cursor = data.get("next_cursor")
            if not cursor:
                break
    return ids


def main():
    print(f"Cloud: {CLOUD} | apply={APPLY}\n")
    public_ids = list_cloudinary_images()
    print(f"Cloudinary images found: {len(public_ids)}")

    # keep only hero images, tokenize
    heroes = {}  # token -> public_id (last wins; flag dupes)
    dupes = []
    for pid in public_ids:
        if not re.search(r"_hero(_|$)", pid, re.I):
            continue
        tok = dish_token_from_public_id(pid)
        if tok in heroes:
            dupes.append((tok, heroes[tok], pid))
        heroes[tok] = pid
    print(f"Hero images: {len(heroes)} unique tokens ({len(dupes)} duplicate tokens)")

    conn = psycopg2.connect(DSN); cur = conn.cursor()
    cur.execute("select id, name from dish where is_active=true")
    dishes = cur.fetchall()
    dish_by_tok = {norm(name): (str(did), name) for did, name in dishes}
    print(f"Active dishes: {len(dishes)}\n")

    matched, unmatched_dishes, unmatched_images = [], [], []
    used_tokens = set()
    for tok, (did, name) in dish_by_tok.items():
        pid = heroes.get(tok) or heroes.get(ALIAS.get(tok, ""))
        if pid:
            matched.append((did, name, pid)); used_tokens.add(tok)
        else:
            unmatched_dishes.append((name, tok))
    unmatched_images = [(t, p) for t, p in heroes.items() if t not in used_tokens]

    print(f"MATCHED: {len(matched)} / {len(dishes)} dishes")
    print(f"UNMATCHED DISHES (no image): {len(unmatched_dishes)}")
    for name, tok in unmatched_dishes[:60]:
        print(f"   - {name!r}  (token {tok})")
    print(f"UNMATCHED IMAGES (no dish): {len(unmatched_images)}")
    for tok, pid in unmatched_images[:60]:
        print(f"   - {pid}  (token {tok})")
    if dupes:
        print(f"\nDUPLICATE TOKENS (review): {len(dupes)}")
        for tok, a, b in dupes[:30]:
            print(f"   - {tok}: {a}  |  {b}")

    if APPLY and matched:
        for did, name, pid in matched:
            url = f"https://res.cloudinary.com/{CLOUD}/image/upload/{pid}"
            cur.execute("""update media_asset set cloudinary_public_id=%s, url=%s
                           where owner_type='dish' and owner_id=%s and kind='hero'""",
                        (pid, url, did))
        conn.commit()
        print(f"\nAPPLIED: updated {len(matched)} media_asset hero rows.")
    elif not APPLY:
        print("\n(dry run — nothing written; re-run with --apply to backfill)")
    cur.close(); conn.close()


if __name__ == "__main__":
    main()
