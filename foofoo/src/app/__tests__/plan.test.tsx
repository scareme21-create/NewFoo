/**
 * plan.tsx tests. Pure helpers (metaLine, applySwap) are fully covered with no mocking —
 * they're the same logic swapMain/MealCard use, just extracted so they're testable in
 * isolation. PlanPage itself gets one render smoke test: the network layer is mocked to
 * fail, proving the whole tree mounts and shows an error + retry (never fake dishes) rather
 * than crashing or rendering blank (the real-world "API unreachable" case).
 */
import { render, screen, waitFor } from '@testing-library/react-native';
import { metaLine, applySwap, type Dish } from '../plan';

// jest-expo's preset doesn't set this, so React warns that async state updates inside
// useEffect (e.g. the recommend-load effect resolving) aren't wrapped in act() — harmless
// here (waitFor already re-renders/asserts correctly) but noisy and occasionally racy
// without it. Documented fix: https://testing-library.com/docs/react-testing-library/api/#act
// @ts-expect-error -- global test env flag, not a typed global
global.IS_REACT_ACT_ENVIRONMENT = true;

// The package's own mock.js pulls in native Worklets init, which throws under jest-expo
// (no native module registered). We only ever use <Animated.View entering={FadeIn...}>,
// so a tiny hand-rolled stand-in (a plain View, ignoring the animation prop) is enough.
jest.mock('react-native-reanimated', () => {
  const { View } = require('react-native');
  return {
    __esModule: true,
    default: { View },
    FadeIn: { duration: () => ({}) },
  };
});
jest.mock('expo-image', () => ({ Image: () => null }));
jest.mock('expo-router', () => ({ router: { back: jest.fn(), replace: jest.fn() } }));
jest.mock('react-native-safe-area-context', () => ({
  useSafeAreaInsets: () => ({ top: 0, bottom: 0, left: 0, right: 0 }),
}));
jest.mock('@/theme', () => ({
  useTheme: () => ({
    colors: {
      background: '#fff', surface: '#fff', surfaceMuted: '#eee', text: '#000',
      textSecondary: '#666', heading: '#000', selected: '#000', onSelected: '#fff',
      check: '#000', border: '#ccc', primary: '#c33',
    },
    fonts: { body: 'body', bodyMedium: 'bodyMedium', bodySemiBold: 'bodySemiBold', headlineBold: 'headlineBold' },
    spacing: { md: 16 },
  }),
}));
jest.mock('@/lib/supabase', () => ({
  supabase: { auth: { getSession: jest.fn().mockResolvedValue({ data: { session: null } }) } },
}));
jest.mock('@/lib/gharApi', () => ({
  getRecommendation: jest.fn().mockResolvedValue({ ok: false, error: { code: 'NETWORK', message: 'unreachable' } }),
  getCuisines: jest.fn().mockResolvedValue({ ok: false, error: { code: 'NETWORK', message: 'unreachable' } }),
  sendFeedback: jest.fn().mockResolvedValue({ ok: true, data: { signal_id: 'sig-1' } }),
  sendAnalytics: jest.fn().mockResolvedValue({ ok: true, data: { event_id: 'evt-1' } }),
}));

const mkDish = (overrides: Partial<Dish> = {}): Dish => ({
  id: 'd1', name: 'Test Dish', desc: 'desc', tags: '#Tag', time: '30 min', cal: 400,
  complexity: 'Easy', ...overrides,
});

describe('metaLine', () => {
  it('joins time, calories (when shown), and complexity with a middot separator', () => {
    const d = mkDish({ time: '30 min', cal: 400, complexity: 'Easy' });
    expect(metaLine(d, true)).toBe('30 min  ·  400 Cal  ·  Easy');
  });

  it('omits calories when showCal is false', () => {
    const d = mkDish({ time: '30 min', cal: 400, complexity: 'Easy' });
    expect(metaLine(d, false)).toBe('30 min  ·  Easy');
  });

  it('omits calories when cal is 0 even if showCal is true (no fake "0 Cal")', () => {
    const d = mkDish({ time: '15 min', cal: 0, complexity: 'Easy' });
    expect(metaLine(d, true)).toBe('15 min  ·  Easy');
  });

  it('drops empty fields entirely rather than leaving a dangling separator', () => {
    const d = mkDish({ time: '', cal: 0, complexity: 'Medium' });
    expect(metaLine(d, true)).toBe('Medium');
  });

  it('returns an empty string when every field is empty', () => {
    const d = mkDish({ time: '', cal: 0, complexity: '' });
    expect(metaLine(d, true)).toBe('');
  });
});

describe('applySwap', () => {
  it('the picked option becomes the main', () => {
    const main = mkDish({ id: 'main' });
    const options = [mkDish({ id: 'o0' }), mkDish({ id: 'o1' }), mkDish({ id: 'o2' })];
    const { main: newMain } = applySwap(main, options, 1);
    expect(newMain.id).toBe('o1');
  });

  it('the old main takes the picked option\'s EXACT slot -- other options never move', () => {
    const main = mkDish({ id: 'main' });
    const options = [mkDish({ id: 'o0' }), mkDish({ id: 'o1' }), mkDish({ id: 'o2' })];
    const { options: newOptions } = applySwap(main, options, 1);
    expect(newOptions.map((o) => o.id)).toEqual(['o0', 'main', 'o2']);
  });

  it('works when swapping the first option (index 0)', () => {
    const main = mkDish({ id: 'main' });
    const options = [mkDish({ id: 'o0' }), mkDish({ id: 'o1' })];
    const { main: newMain, options: newOptions } = applySwap(main, options, 0);
    expect(newMain.id).toBe('o0');
    expect(newOptions.map((o) => o.id)).toEqual(['main', 'o1']);
  });

  it('works when swapping the last option', () => {
    const main = mkDish({ id: 'main' });
    const options = [mkDish({ id: 'o0' }), mkDish({ id: 'o1' })];
    const { main: newMain, options: newOptions } = applySwap(main, options, 1);
    expect(newMain.id).toBe('o1');
    expect(newOptions.map((o) => o.id)).toEqual(['o0', 'main']);
  });

  it('does not mutate the original options array', () => {
    const main = mkDish({ id: 'main' });
    const options = [mkDish({ id: 'o0' }), mkDish({ id: 'o1' })];
    const originalIds = options.map((o) => o.id);
    applySwap(main, options, 0);
    expect(options.map((o) => o.id)).toEqual(originalIds);
  });

  it('a single-option list swaps cleanly (main <-> the only option)', () => {
    const main = mkDish({ id: 'main' });
    const options = [mkDish({ id: 'o0' })];
    const { main: newMain, options: newOptions } = applySwap(main, options, 0);
    expect(newMain.id).toBe('o0');
    expect(newOptions.map((o) => o.id)).toEqual(['main']);
  });
});

describe('PlanPage (render smoke)', () => {
  it('mounts without crashing and shows an error + retry (never fake dishes) when /v1/recommend is unreachable', async () => {
    const PlanPage = require('../plan').default;
    render(<PlanPage />);
    await waitFor(() => expect(screen.getByText(/couldn't reach the kitchen/i)).toBeTruthy());
    expect(screen.getByText('Retry')).toBeTruthy();
    // No hardcoded/placeholder dish should ever stand in as if it were a real recommendation.
    expect(screen.queryByText('Masala Dosa')).toBeNull();
    expect(screen.queryByText('BREAKFAST')).toBeNull();
  });
});
