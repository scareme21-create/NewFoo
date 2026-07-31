-- 017 | signal_event (Event; trustworthy signal; partitioned; UUIDv7; no FK; retained indefinitely)

create table signal_event (
  id             uuid not null default uuid_generate_v7(),
  app_user_id    uuid not null,
  event_source   text not null check (event_source in ('calibration','selection','adhoc_filter','cooked')),
  occurred_at    timestamptz not null,

  dish_id        uuid,
  meal_plan_entry_id uuid,
  source_plate_id uuid,
  meal_slot_id   uuid,
  plan_date      date,

  payload        jsonb not null default '{}'::jsonb,
  strength       text check (strength is null or strength in ('soft','hard','seed','contextual')),

  created_at     timestamptz not null default now(),
  primary key (id, created_at)
) partition by range (created_at);
create index idx_signal_user_time on signal_event(app_user_id, occurred_at desc);
create index idx_signal_source    on signal_event(event_source);
create index idx_signal_dish      on signal_event(dish_id);
select ensure_month_partitions('signal_event', date_trunc('month', now())::date, 3);

comment on table signal_event is 'APPEND ONLY. Do not UPDATE or row-DELETE. Ages out by partition drop (retention).';
