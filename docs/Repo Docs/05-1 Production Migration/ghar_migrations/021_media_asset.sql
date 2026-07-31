-- 021 | media_asset (polymorphic; dish images v1-active, user media dormant)  [A4: orphan-check nightly]

create table media_asset (
  id                   uuid primary key default gen_random_uuid(),
  owner_type           text not null check (owner_type in ('dish','user_recipe','diary','user')),
  owner_id             uuid not null,          -- soft ref (polymorphic; no FK by design)
  cloudinary_public_id text not null,
  url                  text,
  kind                 text,                   -- hero | thumb | step | user_photo
  display_order        int not null default 0,
  created_at           timestamptz not null default now()
);
create index idx_media_owner on media_asset(owner_type, owner_id);
comment on table media_asset is
  'Polymorphic owner (no FK by design). Orphans detected by nightly media_orphan_check (Amendment A4).';
