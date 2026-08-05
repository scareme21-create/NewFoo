"""Database layer: connection pool + startup reference maps + all reads/writes.
All SQL here is written against the frozen schema (migrations 001-031)."""
import json, random, time
import psycopg2
from psycopg2.pool import SimpleConnectionPool
from psycopg2.extras import execute_values, Json, register_uuid
from contextlib import contextmanager
from .settings import settings
from ghar_logging import get_logger
from ghar_errors import retry_transient, InfrastructureError, GharDataError

log = get_logger(__name__)  # -> ghar.database
_pool = None


def _is_transient_db(e: BaseException) -> bool:
    # Connection-level failures (pool hiccup, reset, connect timeout) are transient;
    # constraint violations / bad SQL are not (psycopg2.IntegrityError etc.). §6/§14.
    return isinstance(e, psycopg2.OperationalError)
REF = {"meal_slot": {}, "allergen": {}, "dish_name_to_id": {}, "carb_name_to_id": {},
       "dish_image": {}}  # dish id -> Cloudinary public_id (hero image); empty if unseeded

def init_pool():
    global _pool
    if not settings.SUPABASE_DB_URL:
        return None
    register_uuid()   # parse uuid + uuid[] columns into UUID objects on read
    try:
        # statement_timeout so one hung query can't hang a request (§14). 8s ceiling.
        _pool = SimpleConnectionPool(1, 8, dsn=settings.SUPABASE_DB_URL,
                                     options="-c statement_timeout=8000")
    except Exception:
        # Never log the DSN (it carries the password) — host only isn't available
        # here without parsing, so keep it generic. (spec §2, §13)
        log.exception("Connection pool init failed", extra={"category": "DATABASE"})
        raise
    log.info("Connection pool established (min=1, max=8)", extra={"category": "DATABASE"})
    return _pool

def _checkout_live_conn():
    """getconn() + a liveness probe as one retryable unit (RFC-DBCONN-001 Decision 1).
    Supabase's pooler can kill a pooled connection while it sits idle; getconn() alone
    can't tell a poisoned connection from a healthy one. A connection that fails the
    probe is discarded via putconn(close=True) -- never handed to the caller, never
    silently re-pooled -- so retry_transient's bounded backoff gets a fresh one instead."""
    c = _pool.getconn()
    try:
        with c.cursor() as cur:
            cur.execute("SELECT 1")
    except Exception:
        _pool.putconn(c, close=True)
        raise
    return c

@contextmanager
def conn():
    # Acquire with bounded retry on transient failures (checkout + liveness together);
    # map DB errors to the taxonomy (RFC-DBCONN-001).
    try:
        c = retry_transient(_checkout_live_conn, is_transient=_is_transient_db, label="db.getconn")
    except psycopg2.OperationalError as e:
        raise InfrastructureError("database unavailable", code="DB001", detail=str(e))
    bad = False  # set True the instant we know this connection must never be re-pooled
    try:
        yield c; c.commit()                                  # commit or roll back — no half state (§12)
    except psycopg2.IntegrityError as e:
        c.rollback(); raise GharDataError("database constraint violation", code="DB021", detail=str(e))
    except psycopg2.OperationalError as e:
        # Died mid-request (RFC-DBCONN-001 Decision 2) -- discard below, never re-pool, even
        # if the rollback itself fails on the now-dead connection (finally still runs).
        bad = True
        c.rollback(); raise InfrastructureError("database error", code="DB004", detail=str(e))
    except Exception:
        c.rollback(); raise                                   # GharError / other — roll back, bubble
    finally:
        _pool.putconn(c, close=bad)

def health_counts():
    """(reachable, {dish, ingredient}) for /health. Never raises — fail-closed (§12)."""
    if not settings.SUPABASE_DB_URL or _pool is None:
        return False, {}
    try:
        with conn() as c, c.cursor() as cur:
            cur.execute("select count(*) from dish");       dish = cur.fetchone()[0]
            cur.execute("select count(*) from ingredient"); ingredient = cur.fetchone()[0]
        return True, {"dish": dish, "ingredient": ingredient}
    except Exception:
        log.exception("health DB probe failed", extra={"category": "HEALTH"})
        return False, {}

def load_reference(catalogue):
    """Cache slug->id maps + dish-name->id (names are unique, verified) once at startup."""
    with conn() as c, c.cursor() as cur:
        cur.execute("select slug,id from meal_slot"); REF["meal_slot"]={s:str(i) for s,i in cur.fetchall()}
        cur.execute("select slug,id from allergen");  REF["allergen"]={s:str(i) for s,i in cur.fetchall()}
    REF["dish_name_to_id"] = {d.name: str(d.id) for d in catalogue.values()}
    # support carbs the engine emits by name -> dish id (best-effort; null if absent)
    for nm in ("Steamed Rice", "Phulka", "Roti", "Paratha", "Poori", "Rice"):
        if nm in REF["dish_name_to_id"]:
            REF["carb_name_to_id"][nm] = REF["dish_name_to_id"][nm]
    # dish id -> Cloudinary hero public_id (media_asset). Display-only; a like/swap never
    # depends on it, so absence just means the client shows a placeholder tile (§ soft-signal
    # degrade — an image is never load-bearing). One hero per dish; lowest display_order wins.
    with conn() as c, c.cursor() as cur:
        cur.execute("""select owner_id, cloudinary_public_id from media_asset
                       where owner_type='dish' and kind='hero'
                       order by owner_id, display_order desc""")
        REF["dish_image"] = {str(oid): pid for oid, pid in cur.fetchall()}

def list_cuisine_groups():
    """Active cuisine_group rows for the Plan filter (RFC-CUISINE-002), in the table's own
    display order — no static mirror, no client-side re-sorting."""
    with conn() as c, c.cursor() as cur:
        cur.execute("""select slug, display_name from cuisine_group
                       where is_active=true order by display_order""")
        return [{"slug": s, "display_name": d} for s, d in cur.fetchall()]

def ensure_release(release_id, spine, kb, config):
    with conn() as c, c.cursor() as cur:
        cur.execute("""insert into release (release_id,spine_version,kb_version,config_version)
                       values (%s,%s,%s,%s) on conflict (release_id) do nothing""",
                    (release_id, spine, kb, config))

def resolve_allergen_ids(slugs_or_ids):
    """Map allergen slugs -> ids (idempotent: passes through anything already an id)."""
    out=[]
    for a in slugs_or_ids or []:
        out.append(REF["allergen"].get(a, a))
    return out

# ---------- onboarding ----------
def upsert_user_and_profile(app_user_id, ans, th, allergen_ids, extras=None, calibration_completed=False):
    theta_json = _theta_to_json(th)
    extras = extras or {}
    with conn() as c, c.cursor() as cur:
        cur.execute("""insert into app_user (id) values (%s)
                       on conflict (id) do nothing""", (app_user_id,))
        cur.execute("""
          insert into user_profile
            (app_user_id, home_state, current_city, region, diet, meat_exclusions, is_jain,
             veg_days, weaning_present, spice_ceiling, texture_floor, heaviness_ceiling, allergens_cache,
             income_band, blend, adventurousness, time_route, effort_ceiling, variety_pressure, batch_posture,
             theta, onboarding_raw, onboarding_version, logic_version,
             is_vegan, jain_exclusions, age_band_eldest, age_band_youngest, diet_choice,
             calibration_completed_at)
          values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::uuid[],%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                  %s,%s,%s,%s,%s, case when %s then now() end)
          on conflict (app_user_id) do update set
             home_state=excluded.home_state, current_city=excluded.current_city, region=excluded.region,
             diet=excluded.diet, meat_exclusions=excluded.meat_exclusions, is_jain=excluded.is_jain,
             veg_days=excluded.veg_days, weaning_present=excluded.weaning_present,
             spice_ceiling=excluded.spice_ceiling, texture_floor=excluded.texture_floor,
             heaviness_ceiling=excluded.heaviness_ceiling, allergens_cache=excluded.allergens_cache,
             income_band=excluded.income_band, blend=excluded.blend, adventurousness=excluded.adventurousness,
             time_route=excluded.time_route, effort_ceiling=excluded.effort_ceiling,
             variety_pressure=excluded.variety_pressure, batch_posture=excluded.batch_posture,
             theta=excluded.theta, onboarding_raw=excluded.onboarding_raw,
             onboarding_version=excluded.onboarding_version, logic_version=excluded.logic_version,
             is_vegan=excluded.is_vegan, jain_exclusions=excluded.jain_exclusions,
             age_band_eldest=excluded.age_band_eldest, age_band_youngest=excluded.age_band_youngest,
             diet_choice=excluded.diet_choice,
             calibration_completed_at=coalesce(user_profile.calibration_completed_at, excluded.calibration_completed_at)
        """, (app_user_id, th.home_state, ans.get("current_city"), th.region_zone, th.diet,
              list(th.meat_exclusions), th.is_jain, ans.get("veg_days"), th.weaning_present,
              th.spice_ceiling, th.texture_floor, th.heaviness_ceiling, allergen_ids,
              th.income_band, th.blend, th.adventurousness, th.time_route, th.effort_ceiling,
              th.variety_pressure, bool(th.batch_posture),
              Json(theta_json), Json(ans), "Q15-v1", "D-layer v1.0",
              th.is_vegan, extras.get("jain_exclusions"), extras.get("age_band_eldest"),
              extras.get("age_band_youngest"), extras.get("diet_choice"),
              bool(calibration_completed)))
        # allergen truth rows (safety); cache set above from same ids
        cur.execute("delete from user_allergen where app_user_id=%s", (app_user_id,))
        if allergen_ids:
            execute_values(cur, "insert into user_allergen (app_user_id, allergen_id) values %s",
                           [(app_user_id, aid) for aid in allergen_ids])

def upsert_display_name(app_user_id, display_name):
    """app_user.display_name — denormalized copy of the Supabase Auth display name (set at
    create-id, before the onboarding profile exists), so app-side queries/features never need
    an Auth Admin API call just to show a user's name."""
    with conn() as c, c.cursor() as cur:
        cur.execute("""insert into app_user (id, display_name) values (%s,%s)
                       on conflict (id) do update set display_name=excluded.display_name""",
                    (app_user_id, display_name))

def load_onboarding(app_user_id):
    with conn() as c, c.cursor() as cur:
        cur.execute("select onboarding_raw, allergens_cache from user_profile where app_user_id=%s",
                    (app_user_id,))
        row=cur.fetchone()
        if not row: return None
        raw, cache = row
        raw = raw if isinstance(raw, dict) else json.loads(raw)
        raw["allergens"] = [str(x) for x in (cache or [])]   # authoritative allergen truth
        return raw

# ---------- recommend logging (batched, sampled) ----------
def log_pull_and_plates(app_user_id, th, ctx, plates, gen_ms, candidate_count, release_id, versions):
    slot_id = REF["meal_slot"].get(th.slot)
    context = {"slot": th.slot, "season": th.season, "weather": th.weather,
               "modes": list(th.active_modes), "objective": th.objective, "blend": th.blend}
    sample = random.random() < settings.BREAKDOWN_SAMPLE_RATE
    with conn() as c, c.cursor() as cur:
        cur.execute("""
          insert into recommendation_pull
            (app_user_id, meal_slot_id, plan_date, release_id, spine_version, kb_version, config_version,
             context, gen_ms, candidate_count)
          values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id
        """, (app_user_id, slot_id, ctx.get("date"), release_id,
              versions["spine"], versions["kb"], versions["config"],
              Json(context), gen_ms, candidate_count))
        pull_id = str(cur.fetchone()[0])
        rows=[]
        for p in plates:
            ids=[REF["dish_name_to_id"].get(n) for n in p["heroes"]]
            hero_id = ids[0]
            pair_id = ids[1] if len(ids) > 1 else None
            carb_id = REF["carb_name_to_id"].get(p.get("support_carb"))
            breakdown = p.get("breakdown", {}) if sample else {"sampled": False}
            rows.append((pull_id, app_user_id, p["rank"], p["plate_type"], hero_id, pair_id, carb_id,
                         p["plate_score"], Json(breakdown), Json({"why": p["why"]})))
        execute_values(cur, """
          insert into recommendation_plate
            (pull_id, app_user_id, rank, plate_type, hero_dish_id, pair_dish_id, support_carb_dish_id,
             plate_score, score_breakdown, why_payload) values %s
        """, rows)
    return pull_id

# ---------- feedback ----------
def log_signal(app_user_id, event_source, occurred_at, dish_id=None, source_plate_id=None,
               meal_slot_id=None, plan_date=None, strength=None, payload=None):
    with conn() as c, c.cursor() as cur:
        cur.execute("""
          insert into signal_event
            (app_user_id, event_source, occurred_at, dish_id, source_plate_id, meal_slot_id,
             plan_date, strength, payload)
          values (%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id
        """, (app_user_id, event_source, occurred_at, dish_id, source_plate_id,
              meal_slot_id, plan_date, strength, Json(payload or {})))
        return str(cur.fetchone()[0])

def log_analytics_event(app_user_id, event_type, occurred_at, screen=None, dish_id=None,
                        properties=None, session_id=None):
    """Append a raw UX telemetry row (analytics_event). Separate family from signal_event —
    the engine does NOT consume this in v1 (collected for v2)."""
    with conn() as c, c.cursor() as cur:
        cur.execute("""
          insert into analytics_event
            (app_user_id, event_type, occurred_at, screen, dish_id, properties, session_id)
          values (%s,%s,%s,%s,%s,%s,%s) returning id
        """, (app_user_id, event_type, occurred_at, screen, dish_id, Json(properties or {}), session_id))
        return str(cur.fetchone()[0])

def upsert_meal_plan_entry(app_user_id, plan_date, slot_slug, plate_type, hero_id, pair_id, carb_id,
                           state, source_plate_id):
    slot_id = REF["meal_slot"].get(slot_slug)
    with conn() as c, c.cursor() as cur:
        cur.execute("""
          insert into meal_plan_entry
            (app_user_id, plan_date, meal_slot_id, plate_type, hero_dish_id, pair_dish_id,
             support_carb_dish_id, state, source_recommendation_id,
             selected_at, cooked_at)
          values (%s,%s,%s,%s,%s,%s,%s,%s,%s, case when %s='selected' then now() end,
                  case when %s='cooked' then now() end)
          on conflict (app_user_id, plan_date, meal_slot_id) do update set
             plate_type=excluded.plate_type, hero_dish_id=excluded.hero_dish_id,
             pair_dish_id=excluded.pair_dish_id, support_carb_dish_id=excluded.support_carb_dish_id,
             state=excluded.state, source_recommendation_id=excluded.source_recommendation_id,
             selected_at=coalesce(meal_plan_entry.selected_at, excluded.selected_at),
             cooked_at=coalesce(excluded.cooked_at, meal_plan_entry.cooked_at)
          returning id
        """, (app_user_id, plan_date, slot_id, plate_type, hero_id, pair_id, carb_id, state,
              source_plate_id, state, state))
        return str(cur.fetchone()[0])

def _theta_to_json(th):
    d = dict(th.__dict__)
    d["allergens"] = list(th.allergens)
    d["active_modes"] = list(th.active_modes)
    d["meat_exclusions"] = list(th.meat_exclusions)
    d["selected_cuisine_groups"] = list(th.selected_cuisine_groups)   # RFC-CUISINE-001
    return d
