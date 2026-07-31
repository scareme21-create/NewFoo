-- 012 | Support-carb sequence (carbs are DISHES; this holds the attachable set + order)  (Config/Global)

create table support_carb_sequence (
  id            uuid primary key default gen_random_uuid(),
  carb_dish_id  uuid not null references dish(id) on delete restrict,
  display_order int  not null,
  context_type  text,          -- null=global; later 'region' | 'liquid_hero_type'
  context_key   text,
  relevance     numeric(5,4),  -- v2 learned; null in v1
  is_active     boolean not null default true,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now(),
  unique (carb_dish_id, context_type, context_key)
);
create index idx_carb_seq_order on support_carb_sequence(context_type, context_key, display_order);
create trigger trg_carb_seq_upd before update on support_carb_sequence for each row execute function set_updated_at();
