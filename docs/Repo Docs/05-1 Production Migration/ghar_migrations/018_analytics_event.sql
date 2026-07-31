-- 018 | analytics_event (Analytics; raw UX telemetry; partitioned; UUIDv7; no FK; 3mo retention)

create table analytics_event (
  id           uuid not null default uuid_generate_v7(),
  app_user_id  uuid not null,
  event_type   text not null,                 -- swipe | dwell | like | dislike | share | pageview | tap ...
  occurred_at  timestamptz not null,
  screen       text,
  dish_id      uuid,
  properties   jsonb not null default '{}'::jsonb,
  session_id   uuid,
  created_at   timestamptz not null default now(),
  primary key (id, created_at)
) partition by range (created_at);
create index idx_analytics_user_time on analytics_event(app_user_id, occurred_at desc);
create index idx_analytics_type on analytics_event(event_type);
select ensure_month_partitions('analytics_event', date_trunc('month', now())::date, 3);

comment on table analytics_event is 'APPEND ONLY. Do not UPDATE or row-DELETE. Ages out by partition drop (retention).';
