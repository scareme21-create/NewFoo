-- 001 | Extensions + shared functions
-- Ownership: infrastructure. Safe to re-run (idempotent guards where possible).

create extension if not exists pgcrypto;   -- gen_random_uuid()
create extension if not exists pg_trgm;     -- trigram search index (dish name)

-- UUIDv7 (time-ordered) generator for high-volume event tables.
-- Native uuidv7() exists in PG18+; this pure-plpgsql version is the pre-18 fallback (Supabase).
create or replace function uuid_generate_v7() returns uuid as $$
declare
  unix_ts_ms bytea;
  uuid_bytes bytea;
begin
  unix_ts_ms := substring(int8send((extract(epoch from clock_timestamp()) * 1000)::bigint) from 3);
  uuid_bytes := unix_ts_ms || gen_random_bytes(10);
  -- set version 7
  uuid_bytes := set_byte(uuid_bytes, 6, (b'0111' || get_byte(uuid_bytes, 6)::bit(4))::bit(8)::int);
  -- set variant
  uuid_bytes := set_byte(uuid_bytes, 8, (b'10'   || get_byte(uuid_bytes, 8)::bit(6))::bit(8)::int);
  return encode(uuid_bytes, 'hex')::uuid;
end
$$ language plpgsql volatile;

-- updated_at auto-maintenance
create or replace function set_updated_at() returns trigger as $$
begin
  new.updated_at := now();
  return new;
end
$$ language plpgsql;
