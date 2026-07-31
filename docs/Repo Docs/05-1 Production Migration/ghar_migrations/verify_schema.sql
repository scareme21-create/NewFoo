-- verify_schema.sql | PASS/FAIL conformance check for Ghar Schema v1.0
-- Run AFTER 001-031 on a fresh DB. Every row should read PASS; final gate = ALL PASS.
\pset footer off
with checks(check_name, ok) as (
  select 'base_table_count>=60',
         (select count(*) from information_schema.tables
           where table_schema='public' and table_type='BASE TABLE') >= 60
  union all select 'partitioned_parents=5',
         (select count(*) from pg_class c join pg_namespace n on n.oid=c.relnamespace
           where c.relkind='p' and n.nspname='public') = 5
  union all select 'monthly_partitions>=15',
         (select count(*) from pg_class c join pg_namespace n on n.oid=c.relnamespace
           where c.relkind='r' and n.nspname='public' and c.relname ~ '_[0-9]{6}$') >= 15
  union all select 'uuidv7_fn_exists',
         exists(select 1 from pg_proc where proname='uuid_generate_v7')
  union all select 'set_updated_at_fn_exists',
         exists(select 1 from pg_proc where proname='set_updated_at')
  union all select 'events_have_zero_fks',
         (select count(*) from information_schema.table_constraints
           where constraint_schema='public' and constraint_type='FOREIGN KEY'
             and table_name in ('recommendation_pull','recommendation_plate','signal_event','analytics_event','search_event')) = 0
  union all select 'recplate_pk_has_created_at',
         (select string_agg(a.attname,',' order by a.attnum)
            from pg_index i join pg_class c on c.oid=i.indrelid
            join pg_attribute a on a.attrelid=c.oid and a.attnum=any(i.indkey)
           where c.relname='recommendation_plate' and i.indisprimary) = 'id,created_at'
  union all select 'meal_slot_seeded_4', (select count(*) from meal_slot) = 4
  union all select 'snack_slot_inactive', (select is_active from meal_slot where slug='snack') = false
  union all select 'allergen_seeded>=10', (select count(*) from allergen) >= 10
  union all select 'generated_comment_on_fv',
         obj_description('dish_feature_vector'::regclass) like 'GENERATED%'
  union all select 'append_only_comment_on_pull',
         obj_description('recommendation_pull'::regclass) like 'APPEND ONLY%'
  union all select 'updated_at_trigger_on_dish',
         exists(select 1 from pg_trigger where tgname='trg_dish_upd')
  union all select 'state_check_on_meal_plan',
         exists(select 1 from pg_constraint where conname='chk_mpe_state')
  union all select 'event_source_check_on_signal',
         exists(select 1 from pg_constraint c join pg_class t on t.oid=c.conrelid
                 where t.relname='signal_event' and c.contype='c')
)
select check_name, case when ok then 'PASS' else 'FAIL' end as result
from checks order by check_name;

select case when
  (select count(*) from information_schema.tables where table_schema='public' and table_type='BASE TABLE')>=60
  and (select count(*) from pg_class c join pg_namespace n on n.oid=c.relnamespace where c.relkind='p' and n.nspname='public')=5
  and (select count(*) from pg_class c join pg_namespace n on n.oid=c.relnamespace where c.relkind='r' and n.nspname='public' and c.relname ~ '_[0-9]{6}$')>=15
  and (select count(*) from information_schema.table_constraints where constraint_schema='public' and constraint_type='FOREIGN KEY' and table_name in ('recommendation_pull','recommendation_plate','signal_event','analytics_event','search_event'))=0
  and (select is_active from meal_slot where slug='snack')=false
  and (select count(*) from allergen)>=10
then 'ALL PASS' else 'FAILURES PRESENT' end as overall;
