-- 008 | Release identity + config snapshot  (Config / audit, append-only)  [Amendment A2]

create table release (
  release_id     text primary key,        -- e.g. '2026.07.15-RC2'
  spine_version  text not null,
  kb_version     text not null,
  config_version text not null,
  released_at    timestamptz not null default now(),
  notes          text
);

create table config_snapshot (
  id             uuid primary key default gen_random_uuid(),
  config_version text not null unique,
  spine_version  text not null,
  kb_version     text not null,
  release_id     text references release(release_id),
  snapshot       jsonb not null,
  released_by    text,
  created_at     timestamptz not null default now()
);

comment on table release is 'Append-only. Immutable. Bundles spine/kb/config versions under one operational id.';
comment on table config_snapshot is 'Append-only audit archive of effective config per release. Never edit a row.';
