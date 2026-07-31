# Ghar — Catalogue Seeding & Generated-Artifact Report (v1)

**Date:** Tuesday, July 07, 2026
**Target:** Schema v1.0 (migrations 001–031, verified) on PostgreSQL 16
**Status:** ✅ SEED COMPLETE + VERIFIED — 810 dishes, 100% ingredient join, allergen cache correct

## Pipeline
1. `seed_ghar.py` — loads reference → catalogue → junctions → allergen mappings → sig scores → KB priors → carbs → media.
2. `build_artifacts.py` — computes IDF, materializes safety-critical `allergens_cache`, builds φ feature vectors.

## Inputs (from /mnt/project)
- ghar_dishes_catalogue_v1_LOCKED.csv (810 × 50)
- ingredients_v5.csv (191 → 192 after adding `mixed_vegetables`)
- cuisines_v4.csv (65), cuisine_groups_v4.csv (22), tags_v4.csv (111)
- sig_scores_v1.csv (810), community_priors.csv (19)

## Row counts (post-seed)
| table | rows | | table | rows |
|---|---|---|---|---|
| cuisine_group | 22 | | dish | 810 |
| cuisine | 65 | | dish_cuisine | 810 |
| tag | 111 | | dish_meal_slot | 1415 |
| allergen | 13 | | dish_ingredient | 7205 |
| ingredient | 192 | | signature_score | 810 |
| ingredient_allergen | 45 | | kb_community_prior | 19 |
| support_carb_sequence | 4 | | media_asset | 810 |
| dish_feature_vector | 810 | | catalogue_version | 1 |

## Verification results
- **Ingredient join: 100%** — 0 orphan `dish_ingredient` rows; all 810 dishes have ≥1 ingredient; "unmatched tokens: []".
- **Ingredient normalization aliases applied:** `basmati_rice→rice_basmati`, `coriander_seeds→coriander_powder`, `cumin_powder→cumin_seeds`; `mixed_vegetables` added as its own ingredient (KB E1 expansion to component veg deferred).
- **Coverage:** 810/810 have cuisine, meal slot, sig_score, and φ vector.
- **Allergen cache (SAFETY):** `allergens_cache` == independently recomputed truth for **all 810 (0 mismatch)** AND == catalogue pre-derived allergen string for **all 810 (0 diff)**. Double-confirmed.
- **IDF sanity:** most common ingredients = salt (719 dishes), onion (374), ginger (307) — correct low-IDF tail.
- **φ structure:** 5 groups (sensory / preparation / nutrition / structure / identity) + IDF-weighted ingredient map per dish; scalars normalized to [0,1].

## Notes / carried forward
- `allergens_cache` typed `uuid[]`; loader casts `%s::uuid[]` (fixed).
- Carbs seeded as dishes into `support_carb_sequence`: Phulka, Steamed Rice, Tandoori Roti, Aloo Paratha.
- `snacks` (catalogue) mapped to `snack` slot (seeded inactive per F05).
- φ built here mirrors the frozen spec's structure; final scalar-normalization bounds should be reconciled against the RE config files when the engine is implemented (e.g. spice 1–4, calories 30–800 used as provisional bounds).
- Media: one `hero` `media_asset` per dish at `ghar/dishes/{image_folder}/hero` (Cloudinary public-id convention).

## Re-run
Idempotent against a fresh DB: `create database ghar_seed` → apply 001–031 → `python3 seed_ghar.py` → `python3 build_artifacts.py`.
