-- 019 | search_event (Analytics; incl. zero-result; partitioned; UUIDv7; no FK; 3mo retention)

create table search_event (
  id            uuid not null default uuid_generate_v7(),
  app_user_id   uuid not null,
  query_text    text,
  filters       jsonb not null default '{}'::jsonb,
  result_count  int not null,
  clicked_dish_id uuid,
  occurred_at   timestamptz not null,
  created_at    timestamptz not null default now(),
  primary key (id, created_at)
) partition by range (created_at);
create index idx_search_user_time on search_event(app_user_id, occurred_at desc);
create index idx_search_zero on search_event(result_count) where result_count = 0;
select ensure_month_partitions('search_event', date_trunc('month', now())::date, 3);

comment on table search_event is 'APPEND ONLY. Do not UPDATE or row-DELETE. Ages out by partition drop (retention).';
