-- 015 | recommendation_pull (Event header; partitioned; UUIDv7; no FK)  [+ release_id A2]

create table recommendation_pull (
  id             uuid not null default uuid_generate_v7(),
  app_user_id    uuid not null,               -- soft ref (append-only, anonymizable)
  meal_slot_id   uuid not null,
  plan_date      date,

  release_id     text not null,               -- primary correlation key (A2)
  spine_version  text not null,
  kb_version     text not null,
  config_version text not null,

  context        jsonb not null,              -- DYNAMIC theta snapshot (weather/mode/slot/gain/...)

  gen_ms         int,
  candidate_count int,
  created_at     timestamptz not null default now(),
  primary key (id, created_at)                -- partition col must be in PK
) partition by range (created_at);
create index idx_recpull_user_time on recommendation_pull(app_user_id, created_at desc);
select ensure_month_partitions('recommendation_pull', date_trunc('month', now())::date, 3);

comment on table recommendation_pull is 'APPEND ONLY. Do not UPDATE or row-DELETE. Ages out by partition drop (retention).';
