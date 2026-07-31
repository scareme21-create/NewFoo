-- 031 | Reference-value seed (fixed structural enums only; catalogue seed is separate)

insert into meal_slot (slug, display_name, display_order, is_active) values
  ('breakfast','Breakfast',1,true),
  ('lunch','Lunch',2,true),
  ('dinner','Dinner',3,true),
  ('snack','Snack / Tea-time',4,false)      -- 4th slot seeded inactive (F05)
on conflict (slug) do nothing;

insert into allergen (slug, display_name) values
  ('peanut','Peanut'), ('treenut','Tree nut'), ('dairy','Dairy'),
  ('gluten','Gluten/Wheat'), ('soy','Soy'), ('sesame','Sesame'),
  ('shellfish','Shellfish'), ('egg','Egg'), ('fish','Fish'), ('mustard','Mustard')
on conflict (slug) do nothing;
