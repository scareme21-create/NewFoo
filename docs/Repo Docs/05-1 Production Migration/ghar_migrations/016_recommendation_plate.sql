-- 016 | recommendation_plate (Event detail, per-plate; partitioned; UUIDv7; no FK)

create table recommendation_plate (
  id             uuid not null default uuid_generate_v7(),
  pull_id        uuid not null,               -- soft ref
  app_user_id    uuid not null,               -- denormalized for retention/anonymization
  rank           int  not null check (rank between 1 and 7),

  plate_type     text not null check (plate_type in ('pair','single','standalone')),
  hero_dish_id   uuid not null,
  pair_dish_id   uuid,
  support_carb_dish_id uuid,

  plate_score    numeric not null,
  score_breakdown jsonb not null,             -- compacted to null at 6mo (retention)
  why_payload    jsonb not null,              -- compacted to null at 6mo

  was_picked     boolean not null default false,
  picked_at      timestamptz,

  created_at     timestamptz not null default now(),
  primary key (id, created_at)
) partition by range (created_at);
create index idx_recplate_pull      on recommendation_plate(pull_id);
create index idx_recplate_user_time on recommendation_plate(app_user_id, created_at desc);
create index idx_recplate_hero      on recommendation_plate(hero_dish_id);
select ensure_month_partitions('recommendation_plate', date_trunc('month', now())::date, 3);

comment on table recommendation_plate is 'APPEND ONLY. Do not UPDATE or row-DELETE. Ages out by partition drop (retention).';
