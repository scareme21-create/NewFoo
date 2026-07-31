-- 020 | analytics_daily_agg (Analytics rollup; survives raw purge)

create table analytics_daily_agg (
  day          date not null,
  app_user_id  uuid,                          -- null = global aggregate
  metric       text not null,
  dish_id      uuid,
  value        numeric not null,
  primary key (day, app_user_id, metric, dish_id)
);
comment on table analytics_daily_agg is 'GENERATED - produced by rollup_analytics. Do not hand-edit.';
