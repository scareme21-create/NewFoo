-- 005 | Dish junctions (cuisine / meal-slot / ingredient / tag)  (Global)

create table dish_cuisine (
  dish_id    uuid not null references dish(id) on delete restrict,
  cuisine_id uuid not null references cuisine(id) on delete restrict,
  is_primary boolean not null default false,
  primary key (dish_id, cuisine_id)
);
create index idx_dish_cuisine_cuisine on dish_cuisine(cuisine_id);

create table dish_meal_slot (
  dish_id      uuid not null references dish(id) on delete restrict,
  meal_slot_id uuid not null references meal_slot(id) on delete restrict,
  primary key (dish_id, meal_slot_id)
);

create table dish_ingredient (
  dish_id       uuid not null references dish(id) on delete restrict,
  ingredient_id uuid not null references ingredient(id) on delete restrict,
  role          text check (role is null or role in ('base','primary','enhancer')),  -- enhancer = substitutable
  qty           numeric,  unit text,
  primary key (dish_id, ingredient_id)
);
create index idx_dish_ing_ingredient on dish_ingredient(ingredient_id);

create table dish_tag (
  dish_id uuid not null references dish(id) on delete restrict,
  tag_id  uuid not null references tag(id)  on delete restrict,
  primary key (dish_id, tag_id)
);
create index idx_dish_tag_tag on dish_tag(tag_id);
