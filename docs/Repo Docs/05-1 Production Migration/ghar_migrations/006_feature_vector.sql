-- 006 | Materialized feature vector (phi) + catalogue version  (Derived / Config-audit)

create table catalogue_version (
  version          int primary key,
  dish_count       int not null,
  ingredient_count int not null,
  idf_computed_at  timestamptz,
  note             text,
  created_at       timestamptz not null default now()
);

create table dish_feature_vector (
  dish_id           uuid primary key references dish(id) on delete cascade,
  catalogue_version int  not null,
  idf_version       int  not null,
  vector            jsonb not null,
  ingredient_idf    jsonb not null,
  built_at          timestamptz not null default now()
);

comment on table dish_feature_vector is
  'GENERATED - rebuilt by rebuild_feature_vectors on catalogue/IDF change. Do not hand-edit.';
