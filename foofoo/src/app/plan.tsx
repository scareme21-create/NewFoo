/**
 * Plan page — Day View (the app's Home). Built to UI/UX "Plan Page" (ui ux.pdf slides 10-11),
 * to its ELEMENTS in our finalized cream/terracotta theme (the mockup's green is ignored).
 *
 * LAYOUT:
 *   1. Top bar: search + profile.
 *   2. Controls (single line): Day/Week toggle · "Cal" toggle · filter icon. The filter
 *      icon reveals two dropdowns (hidden by default):
 *        - Cuisine (MULTI-select), fetched live from GET /v1/cuisines (RFC-CUISINE-002).
 *          Sent as /v1/recommend's cuisine_groups (RFC-CUISINE-001, m_cuisine_pref) — a soft
 *          PREFERENCE, never an exclusion, so no cuisine is ever hidden, just re-ranked.
 *        - Meal Type (SINGLE-select: Veg only / Egg / Non-veg only), product name for
 *          session_diet_scope (RFC-DIETFILTER-001). Sent as /v1/recommend's session_diet_scope
 *          — a HARD exclude, tighten-only within the user's onboarding diet ceiling (never
 *          persisted, never widens it). Hidden entirely for veg users (no real narrowing
 *          possible). Named "Meal Type", not "Diet", to avoid implying the profile changed.
 *      Meal (Breakfast/Lunch/Dinner) filter was removed — not needed, all three always show.
 *   3. Three meal cards (Breakfast/Lunch/Dinner). Each: image with time/cal(if on)/complexity
 *      BELOW it · name · description · hashtags + "more options" on one row · like. The
 *      down-arrow reveals swipeable square cards; tapping one REPLACES the main dish and
 *      KEEPS the options open.
 *   4. Grocery List button.
 *   5. Bottom menu bar: Home · Plan(selected) · Pantry · Social · More.
 *
 * DATA CONTRACT:
 *   - Each meal card's main + options come from POST /v1/recommend per slot (Plate[] ranked;
 *     main = rank 1, options = rank 2..k). Plate.heroes -> name, Plate.why -> description.
 *     Re-fetched whenever the Cuisine filter selection changes.
 *   - "Replace main" (swap) -> POST /v1/feedback (event_source='selection') + upserts
 *     meal_plan_entry. Like -> POST /v1/analytics (event_type='like'), engine-inert telemetry.
 *   - "Cal" is a display-only toggle (shows/hides calories in metaLine) — never sent to the engine.
 *
 * UI + local state only; icons are simple placeholder glyphs (swap for an icon set later).
 */
import { useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Image } from 'expo-image';
import Animated, { FadeIn } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useTheme } from '@/theme';
import { supabase } from '@/lib/supabase';
import {
  getRecommendation, sendFeedback, sendAnalytics, getCuisines,
  type Plate, type SessionDietScope,
} from '@/lib/gharApi';
import { dishImageUrl } from '@/lib/images';

export type Dish = {
  id: string;
  name: string;
  desc: string;
  tags: string;
  time: string;        // prep time, e.g. "30 min"
  cal: number;         // calories (shown only when the Cal toggle is on)
  complexity: string;  // "Easy" | "Medium" | "Involved"
  imagePublicId?: string;  // Cloudinary hero public_id (live data only); undefined → placeholder tile
  // Engine ids (present only on live /v1/recommend data, not the sample day) — for feedback.
  plateType?: string;
  heroDishId?: string;
  pairDishId?: string;
  carbDishId?: string;
};
type SlotKey = 'Breakfast' | 'Lunch' | 'Dinner';
type SlotPlan = { slot: SlotKey; main: Dish; options: Dish[] };
type FilterKey = 'Cuisine' | 'MealType';

// RFC-DIETFILTER-001 Decision 4 (allowed-scopes table), mirrored client-side only to decide
// which options to SHOW — the server is the source of truth and re-validates independently.
const MEAL_TYPE_OPTIONS_BY_DIET: Record<string, { slug: SessionDietScope; label: string }[]> = {
  eggetarian: [{ slug: 'VEG', label: 'Veg only' }, { slug: 'EGG', label: 'Egg' }],
  egg:        [{ slug: 'VEG', label: 'Veg only' }, { slug: 'EGG', label: 'Egg' }],
  non_veg: [
    { slug: 'VEG', label: 'Veg only' }, { slug: 'EGG', label: 'Egg' }, { slug: 'NON_VEG', label: 'Non-veg only' },
  ],
  // veg intentionally omitted — ALL == VEG for a veg user, so the filter has nothing to narrow.
};

const DESC = 'A popular and iconic dish — placeholder copy until real dish descriptions are wired.';
const mk = (id: string, name: string, tags: string, time: string, cal: number, complexity: string): Dish =>
  ({ id, name, desc: DESC, tags, time, cal, complexity });

// PLACEHOLDER day plan — real main+options come from POST /v1/recommend per slot.
const DAY: SlotPlan[] = [
  {
    slot: 'Breakfast',
    main: mk('b0', 'Masala Dosa', '#South Indian #Crepe #Vegan', '30 min', 350, 'Medium'),
    options: [
      mk('b1', 'Poha', '#Light #Savoury #Vegan', '15 min', 250, 'Easy'),
      mk('b2', 'Aloo Paratha', '#Filling #Wheat', '25 min', 400, 'Medium'),
      mk('b3', 'Idli Sambar', '#Steamed #South', '20 min', 300, 'Easy'),
      mk('b4', 'Upma', '#Light #Savoury', '15 min', 260, 'Easy'),
      mk('b5', 'Besan Chilla', '#Protein #Savoury', '20 min', 280, 'Easy'),
      mk('b6', 'Paneer Paratha', '#Filling #Paneer', '30 min', 450, 'Medium'),
    ],
  },
  {
    slot: 'Lunch',
    main: mk('l0', 'Rajma Chawal', '#Rice #Protein #Comfort', '40 min', 550, 'Medium'),
    options: [
      mk('l1', 'Chole Bhature', '#Fried #Indulgent', '45 min', 700, 'Involved'),
      mk('l2', 'Veg Thali', '#Balanced #Variety', '50 min', 600, 'Involved'),
      mk('l3', 'Dal Tadka', '#Light #Protein', '30 min', 350, 'Easy'),
      mk('l4', 'Bisi Bele Bath', '#Rice #South', '40 min', 500, 'Medium'),
      mk('l5', 'Kadhi Chawal', '#Comfort #Tangy', '35 min', 450, 'Medium'),
      mk('l6', 'Veg Biryani', '#Rice #Festive', '55 min', 620, 'Involved'),
    ],
  },
  {
    slot: 'Dinner',
    main: mk('d0', 'Paneer Butter Masala', '#Rich #Paneer', '40 min', 600, 'Medium'),
    options: [
      mk('d1', 'Palak Paneer', '#Greens #Paneer', '35 min', 450, 'Medium'),
      mk('d2', 'Veg Pulao', '#Rice #Light', '30 min', 400, 'Easy'),
      mk('d3', 'Baingan Bharta', '#Smoky #Vegan', '35 min', 300, 'Medium'),
      mk('d4', 'Mixed Veg Curry', '#Veggies #Light', '30 min', 320, 'Easy'),
      mk('d5', 'Dal Makhani', '#Rich #Protein', '50 min', 500, 'Involved'),
      mk('d6', 'Malai Kofta', '#Rich #Festive', '55 min', 650, 'Involved'),
    ],
  },
];

const TABS = ['Home', 'Plan', 'Pantry', 'Social', 'More'];
const SLOT_KEYS: SlotKey[] = ['Breakfast', 'Lunch', 'Dinner'];
// Display name only — "Meal Type" in product language, never "Diet" (RFC-DIETFILTER-001
// Decision 1: avoids implying the user's onboarding profile changed).
const FILTER_LABEL: Record<FilterKey, string> = { Cuisine: 'Cuisine', MealType: 'Meal Type' };

/** Map an engine Plate → the Plan's Dish. time/calories/complexity/hashtags aren't in the
 *  Plate model yet, so they degrade to empty until the backend surfaces dish metadata. */
function plateToDish(p: Plate): Dish {
  return {
    id: `r${p.rank}-${p.heroes.join('+')}`,
    name: p.heroes.join(' + '),
    desc: p.why,
    tags: p.tags.map((tg) => `#${tg}`).join(' '),
    time: p.total_mins ? `${p.total_mins} min` : '',
    cal: p.calories ?? 0,
    complexity: p.difficulty ?? '',
    imagePublicId: p.image_public_id ?? undefined,
    plateType: p.plate_type,
    heroDishId: p.hero_dish_ids[0] ?? undefined,
    pairDishId: p.hero_dish_ids[1] ?? undefined,
    carbDishId: p.support_carb_dish_id ?? undefined,
  };
}

/** Positional swap: the picked option becomes the main, and the old main takes the picked
 *  option's exact slot in the options list — options never jump to the front. Pure/exported
 *  so it's testable without mounting the page. */
export function applySwap(main: Dish, options: Dish[], index: number): { main: Dish; options: Dish[] } {
  const picked = options[index];
  const newOptions = options.slice();
  newOptions[index] = main;
  return { main: picked, options: newOptions };
}

export default function PlanPage() {
  const t = useTheme();
  const insets = useSafeAreaInsets();

  const [weekView, setWeekView] = useState(false);
  const [showCal, setShowCal] = useState(false);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [openFilter, setOpenFilter] = useState<FilterKey | null>(null);
  // Selected cuisine slugs (soft PREFERENCE) + at most one Meal Type scope (HARD exclude,
  // RFC-DIETFILTER-001) — both sent live to /v1/recommend; changing either re-fetches the day.
  const [filters, setFilters] = useState<Record<FilterKey, string[]>>({ Cuisine: [], MealType: [] });

  // Per-slot main + its ordered options, as state so a swap preserves option positions.
  const [plan, setPlan] = useState<Record<SlotKey, { main: Dish; options: Dish[] }>>({
    Breakfast: { main: DAY[0].main, options: DAY[0].options },
    Lunch: { main: DAY[1].main, options: DAY[1].options },
    Dinner: { main: DAY[2].main, options: DAY[2].options },
  });
  const [expanded, setExpanded] = useState<Record<SlotKey, boolean>>({
    Breakfast: false, Lunch: false, Dinner: false,
  });
  const [liked, setLiked] = useState<string[]>([]);
  // True when the placeholder day is showing because /v1/recommend couldn't be reached.
  const [usingSample, setUsingSample] = useState(false);
  // Signed-in user id (captured on load) — used to attribute feedback.
  const [uid, setUid] = useState<string | null>(null);
  // Live cuisine_group master (RFC-CUISINE-002) — empty until fetched; an empty/errored
  // response just leaves the filter with nothing to show, it never crashes the Plan page.
  const [cuisineGroups, setCuisineGroups] = useState<{ slug: string; label: string }[]>([]);
  // The signed-in user's onboarding diet (from theta, captured off the first live /v1/recommend
  // response) — gates which Meal Type options show. Null until a live response lands, in which
  // case the filter stays hidden rather than guessing (RFC-DIETFILTER-001 Decision 5).
  const [userDiet, setUserDiet] = useState<string | null>(null);
  const mealTypeOptions = userDiet ? (MEAL_TYPE_OPTIONS_BY_DIET[userDiet] ?? []) : [];
  const FILTER_OPTIONS: Record<FilterKey, { slug: string; label: string }[]> = {
    Cuisine: cuisineGroups,
    MealType: mealTypeOptions,
  };
  const FILTER_KEYS = (Object.keys(FILTER_OPTIONS) as FilterKey[]).filter(
    (k) => k !== 'MealType' || mealTypeOptions.length > 0,
  );

  // Load the day from the engine: one /v1/recommend per slot, re-fetched whenever the cuisine
  // filter selection changes (RFC-CUISINE-001 — a soft preference, sent live). If any slot fails
  // (offline / API unreachable / no stored profile yet), keep the placeholder day and flag it.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      const { data } = await supabase.auth.getSession();
      const sessionUid = data.session?.user?.id ?? null;
      if (!cancelled) setUid(sessionUid);
      const date = new Date().toISOString().slice(0, 10);
      const mealTypeScope: SessionDietScope = (filters.MealType[0] as SessionDietScope) ?? 'ALL';
      const results = await Promise.all(
        SLOT_KEYS.map((s) => getRecommendation(
          sessionUid, { slot: s.toLowerCase(), date, modes: [] }, 7, null, 'recommend',
          filters.Cuisine, mealTypeScope,
        )),
      );
      if (cancelled) return;
      const next = {} as Record<SlotKey, { main: Dish; options: Dish[] }>;
      let allOk = true;
      SLOT_KEYS.forEach((s, i) => {
        const r = results[i];
        if (r.ok && r.data.plates.length > 0) {
          next[s] = { main: plateToDish(r.data.plates[0]), options: r.data.plates.slice(1).map(plateToDish) };
        } else {
          allOk = false;
        }
      });
      if (allOk) { setPlan(next); setUsingSample(false); } else { setUsingSample(true); }
      // Diet is stable per user regardless of slot — pick it up off the first live theta.
      const firstLive = results.find((r) => r.ok);
      if (firstLive?.ok) setUserDiet(firstLive.data.theta.diet);
    })();
    return () => { cancelled = true; };
  }, [filters.Cuisine, filters.MealType]);

  // Live cuisine filter options (RFC-CUISINE-002). Non-essential to generating a plan, so a
  // failed/empty fetch just leaves the filter empty rather than blocking the page.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      const r = await getCuisines();
      if (cancelled) return;
      if (r.ok) setCuisineGroups(r.data.groups.map((g) => ({ slug: g.slug, label: g.display_name })));
    })();
    return () => { cancelled = true; };
  }, []);

  function toggleFilterOption(key: FilterKey, opt: string) {
    setFilters((cur) => {
      const has = cur[key].includes(opt);
      if (key === 'MealType') {
        // Single-select radio: tapping the active option clears it back to ALL (no scope);
        // tapping another replaces it — never more than one scope at a time.
        return { ...cur, MealType: has ? [] : [opt] };
      }
      return { ...cur, [key]: has ? cur[key].filter((x) => x !== opt) : [...cur[key], opt] };
    });
  }
  function swapMain(slot: SlotKey, index: number) {
    const { main, options } = plan[slot];
    const { main: picked, options: newOptions } = applySwap(main, options, index);
    setPlan((cur) => ({ ...cur, [slot]: { main: picked, options: newOptions } }));
    // Record the choice as a selection -> meal_plan_entry (best-effort; only on live data,
    // where we have real dish ids — the sample day has none). Degrades if unreachable.
    if (uid && picked.heroDishId) {
      void sendFeedback({
        user_id: uid,
        event_source: 'selection',
        slot: slot.toLowerCase(),
        plan_date: new Date().toISOString().slice(0, 10),
        select: {
          plate_type: picked.plateType,
          hero_dish_id: picked.heroDishId,
          pair_dish_id: picked.pairDishId,
          support_carb_dish_id: picked.carbDishId,
          state: 'selected',
        },
      }).then((r) => { if (!r.ok) console.warn('[feedback:selection]', r.error.code); });
    }
  }
  function toggleLike(id: string, heroDishId?: string) {
    const willLike = !liked.includes(id);
    setLiked((cur) => (cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id]));
    // Telemetry: log a 'like' when liking a live dish (analytics_event; engine-inert in v1,
    // collected for v2). Dislike stays dormant. Best-effort; only on live data with an id.
    if (willLike && uid && heroDishId) {
      void sendAnalytics(uid, 'like', { screen: 'plan', dishId: heroDishId })
        .then((r) => { if (!r.ok) console.warn('[analytics:like]', r.error.code); });
    }
  }

  return (
    <View style={[styles.root, { backgroundColor: t.colors.background }]}>
      {/* 1. Top bar */}
      <View style={[styles.topbar, { paddingTop: insets.top + 8, borderBottomColor: t.colors.border }]}>
        <View style={[styles.search, { backgroundColor: t.colors.surface, borderColor: t.colors.border }]}>
          <Glyph.Search color={t.colors.textSecondary} />
          <Text style={[styles.searchText, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
            Search dishes
          </Text>
        </View>
        <Pressable style={[styles.profile, { borderColor: t.colors.border, backgroundColor: t.colors.surface }]} hitSlop={6}>
          <Glyph.Profile color={t.colors.textSecondary} />
        </Pressable>
      </View>

      {/* 2. Controls — single line: view · Cal · filter icon */}
      <View style={styles.controls}>
        <View style={styles.controlsRow}>
          <Pressable
            onPress={() => setWeekView((v) => !v)}
            style={[styles.pillBtn, { borderColor: t.colors.border, backgroundColor: t.colors.surface }]}
            hitSlop={6}>
            <Text style={[styles.pillIcon, { color: t.colors.text }]}>{weekView ? '▦' : '☰'}</Text>
            <Text style={[styles.pillText, { color: t.colors.textSecondary, fontFamily: t.fonts.bodyMedium }]}>
              {weekView ? 'Week' : 'Day'}
            </Text>
          </Pressable>

          <Pressable
            onPress={() => setShowCal((v) => !v)}
            style={[styles.calPill, { backgroundColor: showCal ? t.colors.primary : t.colors.surface, borderColor: showCal ? t.colors.primary : t.colors.border }]}
            hitSlop={6}>
            <Text style={[styles.pillText, { color: showCal ? t.colors.onSelected : t.colors.textSecondary, fontFamily: t.fonts.bodySemiBold }]}>
              Cal
            </Text>
          </Pressable>

          <View style={{ flex: 1 }} />

          <Pressable
            onPress={() => { setFiltersOpen((v) => !v); setOpenFilter(null); }}
            style={[styles.filterIconBtn, { backgroundColor: filtersOpen ? t.colors.primary : t.colors.surface, borderColor: filtersOpen ? t.colors.primary : t.colors.border }]}
            hitSlop={6}>
            <Glyph.Funnel color={filtersOpen ? t.colors.onSelected : t.colors.text} />
          </Pressable>
        </View>

        {/* Filters — hidden until the filter icon is tapped. Cuisine is multi-select (soft
            preference); Meal Type is single-select (hard exclude, RFC-DIETFILTER-001). */}
        {filtersOpen && (
          <View style={styles.filterArea}>
            <View style={styles.filterPills}>
              {FILTER_KEYS.map((key) => {
                const count = filters[key].length;
                const active = openFilter === key || count > 0;
                return (
                  <Pressable
                    key={key}
                    onPress={() => setOpenFilter((cur) => (cur === key ? null : key))}
                    style={[styles.filterPill, { backgroundColor: active ? t.colors.surfaceMuted : t.colors.surface, borderColor: openFilter === key ? t.colors.primary : t.colors.border }]}>
                    <Text style={[styles.filterPillText, { color: t.colors.text, fontFamily: t.fonts.bodyMedium }]}>
                      {FILTER_LABEL[key]}{count ? ` (${count})` : ''}  ▾
                    </Text>
                  </Pressable>
                );
              })}
            </View>
            {openFilter && (
              <ScrollView
                style={[styles.dropdown, { backgroundColor: t.colors.surface, borderColor: t.colors.border }]}
                nestedScrollEnabled
                showsVerticalScrollIndicator={false}>
                <Text style={[styles.dropdownHint, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
                  {openFilter === 'MealType'
                    ? 'Narrow today’s meals to just this — tap again to clear.'
                    : 'Lean toward these — nothing is excluded.'}
                </Text>
                {FILTER_OPTIONS[openFilter].length === 0 && (
                  <Text style={[styles.dropdownText, { color: t.colors.textSecondary, fontFamily: t.fonts.body, padding: 14 }]}>
                    {openFilter === 'MealType' ? 'No options available' : 'Cuisines unavailable'}
                  </Text>
                )}
                {FILTER_OPTIONS[openFilter].map((opt) => {
                  const on = filters[openFilter].includes(opt.slug);
                  return (
                    <Pressable key={opt.slug} onPress={() => toggleFilterOption(openFilter, opt.slug)} style={styles.dropdownRow}>
                      <Text style={[styles.dropdownText, { color: t.colors.text, fontFamily: t.fonts.body }]}>{opt.label}</Text>
                      <View style={[styles.check, { borderColor: on ? t.colors.primary : t.colors.border, backgroundColor: on ? t.colors.primary : 'transparent' }]}>
                        {on && <Text style={{ color: t.colors.onSelected, fontSize: 12, lineHeight: 14 }}>✓</Text>}
                      </View>
                    </Pressable>
                  );
                })}
              </ScrollView>
            )}
          </View>
        )}
      </View>

      {weekView ? (
        <View style={styles.weekPlaceholder}>
          <Text style={[styles.weekText, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
            Week view — coming soon.
          </Text>
        </View>
      ) : (
        <ScrollView style={styles.body} contentContainerStyle={{ paddingBottom: 24 }} showsVerticalScrollIndicator={false}>
          {usingSample && (
            <Text style={[styles.sampleNote, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
              Showing sample meals — couldn't reach the kitchen.
            </Text>
          )}
          {/* 3. Meal cards — always all three slots (Meal filter removed) */}
          {SLOT_KEYS.map((slot) => (
            <MealCard
              key={slot}
              slot={slot}
              dish={plan[slot].main}
              options={plan[slot].options}
              showCal={showCal}
              expanded={expanded[slot]}
              liked={liked}
              onToggleExpand={() => setExpanded((cur) => ({ ...cur, [slot]: !cur[slot] }))}
              onLike={toggleLike}
              onPick={(i) => swapMain(slot, i)}
            />
          ))}

          {/* 4. Grocery list */}
          <Pressable style={({ pressed }) => [styles.grocery, { backgroundColor: t.colors.selected, opacity: pressed ? 0.9 : 1 }]}>
            <Text style={[styles.groceryText, { color: t.colors.onSelected, fontFamily: t.fonts.bodySemiBold }]}>
              Grocery List
            </Text>
          </Pressable>
        </ScrollView>
      )}

      {/* 5. Bottom menu bar */}
      <View style={[styles.tabbar, { paddingBottom: insets.bottom + 10, backgroundColor: t.colors.surface, borderTopColor: t.colors.border }]}>
        {TABS.map((tab) => {
          const on = tab === 'Plan';
          return (
            <Pressable key={tab} style={styles.tab} hitSlop={4}>
              <View style={[styles.tabTile, { backgroundColor: on ? t.colors.primary : t.colors.surfaceMuted }]}>
                <Text style={[styles.tabIcon, { color: on ? t.colors.onSelected : t.colors.text }]}>
                  {TAB_ICON[tab]}
                </Text>
                <Text style={[styles.tabLabel, { color: on ? t.colors.onSelected : t.colors.textSecondary, fontFamily: on ? t.fonts.bodySemiBold : t.fonts.bodyMedium }]}>
                  {tab}
                </Text>
              </View>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

/** A rectangle meal card: image (with meta below it) + name/desc/tags, and an expandable
 *  row of square replacement options. */
function MealCard({ slot, dish, options, showCal, expanded, liked, onToggleExpand, onLike, onPick }: {
  slot: SlotKey; dish: Dish; options: Dish[]; showCal: boolean; expanded: boolean; liked: string[];
  onToggleExpand: () => void; onLike: (id: string, heroDishId?: string) => void; onPick: (index: number) => void;
}) {
  const t = useTheme();
  return (
    <View style={styles.mealBlock}>
      <Text style={[styles.slotLabel, { color: t.colors.textSecondary, fontFamily: t.fonts.bodySemiBold }]}>
        {slot.toUpperCase()}
      </Text>
      <View style={[styles.card, { backgroundColor: t.colors.surface, borderColor: t.colors.border }]}>
        <View style={styles.cardTop}>
          {(() => {
            const uri = dishImageUrl(dish.imagePublicId, { width: 84, height: 84 });
            return uri
              ? <Image source={{ uri }} style={[styles.cardImage, { backgroundColor: t.colors.surfaceMuted }]} contentFit="cover" transition={200} />
              : <View style={[styles.cardImage, { backgroundColor: t.colors.surfaceMuted }]} />;
          })()}
          <View style={styles.cardBody}>
            <View style={styles.cardTitleRow}>
              <Text numberOfLines={1} style={[styles.dishName, { color: t.colors.heading, fontFamily: t.fonts.headlineBold }]}>
                {dish.name}
              </Text>
              <Pressable onPress={() => onLike(dish.id, dish.heroDishId)} hitSlop={8}>
                <Text style={{ color: liked.includes(dish.id) ? t.colors.primary : t.colors.textSecondary, fontSize: 20 }}>
                  {liked.includes(dish.id) ? '♥' : '♡'}
                </Text>
              </Pressable>
            </View>
            <Text numberOfLines={1} style={[styles.desc, { color: t.colors.text, fontFamily: t.fonts.body }]}>
              {dish.desc}
            </Text>
            <View style={styles.tagsRow}>
              <Text numberOfLines={1} style={[styles.tags, { color: t.colors.primary, fontFamily: t.fonts.bodyMedium }]}>
                {dish.tags}
              </Text>
              <Pressable onPress={onToggleExpand} hitSlop={6} style={styles.moreInline}>
                <Text style={[styles.moreLabel, { color: t.colors.textSecondary, fontFamily: t.fonts.bodyMedium }]}>
                  Options {expanded ? '⌃' : '⌄'}
                </Text>
              </Pressable>
            </View>
            {/* Time · calories (if on) · complexity — below the tags (change 1) */}
            <Text numberOfLines={1} style={[styles.meta, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
              {metaLine(dish, showCal)}
            </Text>
          </View>
        </View>
      </View>

      {expanded && (
        <Animated.View entering={FadeIn.duration(250)}>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.optionsRow}>
            {options.map((o, i) => (
              <Pressable
                key={o.id}
                onPress={() => onPick(i)}
                style={[styles.optionCard, { backgroundColor: t.colors.surface, borderColor: t.colors.border, borderWidth: 1 }]}>
                <View style={[styles.optionImage, { backgroundColor: t.colors.surfaceMuted, overflow: 'hidden' }]}>
                  {(() => {
                    const uri = dishImageUrl(o.imagePublicId, { width: 112, height: 84 });
                    return uri ? <Image source={{ uri }} style={StyleSheet.absoluteFill} contentFit="cover" transition={200} /> : null;
                  })()}
                  <Pressable onPress={() => onLike(o.id, o.heroDishId)} hitSlop={6} style={styles.optionHeart}>
                    <Text style={{ color: liked.includes(o.id) ? t.colors.primary : t.colors.textSecondary, fontSize: 14 }}>
                      {liked.includes(o.id) ? '♥' : '♡'}
                    </Text>
                  </Pressable>
                </View>
                <Text numberOfLines={1} style={[styles.optionName, { color: t.colors.text, fontFamily: t.fonts.bodySemiBold }]}>
                  {o.name}
                </Text>
                <Text numberOfLines={1} style={[styles.optionMeta, { color: t.colors.textSecondary, fontFamily: t.fonts.body }]}>
                  {metaLine(o, showCal)}
                </Text>
                <Text numberOfLines={1} style={[styles.optionTags, { color: t.colors.primary, fontFamily: t.fonts.bodyMedium }]}>
                  {o.tags}
                </Text>
              </Pressable>
            ))}
          </ScrollView>
        </Animated.View>
      )}
    </View>
  );
}

export function metaLine(d: Dish, showCal: boolean): string {
  return [d.time, showCal && d.cal > 0 ? `${d.cal} Cal` : null, d.complexity].filter(Boolean).join('  ·  ');
}

// --- Placeholder glyphs (built from views; swap for a real icon set later) ---
const Glyph = {
  Search: ({ color }: { color: string }) => (
    <View style={{ width: 16, height: 16, justifyContent: 'center', alignItems: 'center' }}>
      <View style={{ width: 11, height: 11, borderRadius: 6, borderWidth: 1.6, borderColor: color }} />
      <View style={{ position: 'absolute', right: 0, bottom: 1, width: 5, height: 1.6, borderRadius: 1, backgroundColor: color, transform: [{ rotate: '45deg' }] }} />
    </View>
  ),
  Profile: ({ color }: { color: string }) => (
    <View style={{ width: 18, height: 18, alignItems: 'center', justifyContent: 'flex-start' }}>
      <View style={{ width: 7, height: 7, borderRadius: 4, backgroundColor: color, marginTop: 1 }} />
      <View style={{ width: 14, height: 8, borderTopLeftRadius: 7, borderTopRightRadius: 7, backgroundColor: color, marginTop: 1 }} />
    </View>
  ),
  Funnel: ({ color }: { color: string }) => (
    <View style={{ width: 18, height: 16, alignItems: 'center', justifyContent: 'center', gap: 2.5 }}>
      <View style={{ width: 16, height: 2, borderRadius: 1, backgroundColor: color }} />
      <View style={{ width: 10, height: 2, borderRadius: 1, backgroundColor: color }} />
      <View style={{ width: 4, height: 2, borderRadius: 1, backgroundColor: color }} />
    </View>
  ),
};

const TAB_ICON: Record<string, string> = {
  Home: '⌂', Plan: '▦', Pantry: '▤', Social: '◍', More: '⋯',
};

const styles = StyleSheet.create({
  root: { flex: 1 },

  topbar: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: 16, paddingBottom: 10, borderBottomWidth: 1 },
  search: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: 8, height: 44, borderRadius: 22, borderWidth: 1, paddingHorizontal: 14 },
  searchText: { fontSize: 15 },
  profile: { width: 44, height: 44, borderRadius: 22, borderWidth: 1, alignItems: 'center', justifyContent: 'center' },

  controls: { paddingHorizontal: 16, paddingTop: 12 },
  controlsRow: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  pillBtn: { flexDirection: 'row', alignItems: 'center', gap: 6, height: 38, borderRadius: 12, borderWidth: 1, paddingHorizontal: 12 },
  pillIcon: { fontSize: 16 },
  pillText: { fontSize: 13 },
  calPill: { height: 38, borderRadius: 12, borderWidth: 1, paddingHorizontal: 16, alignItems: 'center', justifyContent: 'center' },
  filterIconBtn: { width: 40, height: 38, borderRadius: 12, borderWidth: 1, alignItems: 'center', justifyContent: 'center' },

  filterArea: { marginTop: 10 },
  filterPills: { flexDirection: 'row', gap: 8, flexWrap: 'wrap' },
  filterPill: { height: 34, borderRadius: 17, borderWidth: 1, paddingHorizontal: 14, alignItems: 'center', justifyContent: 'center' },
  filterPillText: { fontSize: 13 },
  dropdown: { marginTop: 8, borderRadius: 12, borderWidth: 1, overflow: 'hidden', maxHeight: 280 },
  dropdownHint: { fontSize: 11, lineHeight: 15, paddingHorizontal: 14, paddingTop: 10, paddingBottom: 2 },
  dropdownRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 14, paddingVertical: 11 },
  dropdownText: { fontSize: 14 },
  check: { width: 20, height: 20, borderRadius: 6, borderWidth: 1.5, alignItems: 'center', justifyContent: 'center' },

  body: { flex: 1, paddingHorizontal: 16 },
  sampleNote: { fontSize: 12, lineHeight: 16, textAlign: 'center', marginTop: 8 },
  mealBlock: { marginTop: 4 },
  slotLabel: { fontSize: 12, letterSpacing: 1, marginTop: 10, marginBottom: 6 },
  card: { borderRadius: 16, borderWidth: 1, padding: 10 },
  cardTop: { flexDirection: 'row', gap: 12, alignItems: 'center' },
  cardImage: { width: 84, height: 84, borderRadius: 12 },
  meta: { fontSize: 11, lineHeight: 15, marginTop: 6 },
  cardBody: { flex: 1, minWidth: 0 },
  cardTitleRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 },
  dishName: { fontSize: 18, lineHeight: 23, flex: 1 },
  desc: { fontSize: 13, lineHeight: 17, marginTop: 4 },
  tagsRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8, marginTop: 6 },
  tags: { fontSize: 12, lineHeight: 16, flex: 1 },
  moreInline: { paddingVertical: 2 },
  moreLabel: { fontSize: 13 },

  optionsRow: { gap: 10, paddingVertical: 12, paddingRight: 8 },
  optionCard: { width: 128, borderRadius: 14, padding: 8 },
  optionImage: { height: 84, borderRadius: 10, marginBottom: 8 },
  optionHeart: { position: 'absolute', top: 6, right: 6, width: 24, height: 24, borderRadius: 12, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,255,255,0.85)' },
  optionName: { fontSize: 13, lineHeight: 17 },
  optionMeta: { fontSize: 10, lineHeight: 14, marginTop: 3 },
  optionTags: { fontSize: 10, lineHeight: 14, marginTop: 3 },

  grocery: { height: 56, borderRadius: 16, alignItems: 'center', justifyContent: 'center', marginTop: 24 },
  groceryText: { fontSize: 16 },

  weekPlaceholder: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  weekText: { fontSize: 15 },

  tabbar: { flexDirection: 'row', borderTopWidth: 1, paddingTop: 10, paddingHorizontal: 10, gap: 8 },
  tab: { flex: 1 },
  tabTile: { height: 64, borderRadius: 18, alignItems: 'center', justifyContent: 'center', gap: 5, paddingHorizontal: 4 },
  tabIcon: { fontSize: 26, lineHeight: 28 },
  tabLabel: { fontSize: 12, lineHeight: 15 },
});
