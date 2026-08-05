/**
 * final-dish.tsx (the cold-start calibration grid, RFC-CALIB-001) tests:
 *  - renders without crashing and shows an error + retry (never fake dishes) when calibration
 *    mode is unreachable.
 *  - the screen is SKIPPABLE (spec §6, frozen): Finish/Skip must never be disabled, with
 *    zero or many likes -- this was a real regression fixed by RFC-CALIB-001 (the screen was
 *    wrongly non-skippable before), so it's worth locking in as a test, not just a memory.
 *  - a tap on a live (real dish id) cell posts /v1/feedback with the cell's cell_role, never
 *    surfaced in the UI text itself.
 */
import { render, screen, waitFor, fireEvent, cleanup } from '@testing-library/react-native';
import FinalDishSelection from '../final-dish';

// @ts-expect-error -- global test env flag, not a typed global
global.IS_REACT_ACT_ENVIRONMENT = true;

jest.mock('react-native-reanimated', () => {
  const { View } = require('react-native');
  return { __esModule: true, default: { View }, FadeIn: { duration: () => ({}) } };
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
      textSecondary: '#666', heading: '#000', selected: '#000', onSelected: '#fff', check: '#000',
    },
    fonts: { body: 'body', bodyMedium: 'bodyMedium', bodySemiBold: 'bodySemiBold', headlineBold: 'headlineBold' },
    spacing: { md: 16 },
  }),
}));
// A realistic default answers shape (mirrors OnboardingContext's INITIAL_ANSWERS) --
// toProfilePayload assumes array fields are always arrays, never undefined. Defined OUTSIDE
// the mock factory so the SAME object is returned on every call -- final-dish.tsx's load
// effect depends on [answers], so a mock that returned a fresh literal per call would look
// like a changed dependency on every render and loop the fetch forever.
const mockAnswers = {
  householdType: 'couple', workingProfessionals: null, homeState: 'Punjab', location: null,
  diet: 'veg', jainExclusions: [], meatPreferences: [], vegDays: [], allergens: [],
  allergensOther: '', medicalConditions: [], medicalConditionsOther: '',
  ageSingle: null, ageEldest: null, ageYoungest: null, whoCooks: null,
  eatOutFrequency: null, cookingObjective: null,
};
jest.mock('@/onboarding/OnboardingContext', () => ({
  useOnboarding: () => ({ answers: mockAnswers, setAnswers: jest.fn(), reset: jest.fn() }),
}));
jest.mock('@/lib/supabase', () => ({
  supabase: { auth: { getSession: jest.fn().mockResolvedValue({ data: { session: { user: { id: 'uid-1' } } } }) } },
}));

const mockGetRecommendation = jest.fn();
const mockSubmitOnboarding = jest.fn().mockResolvedValue({ ok: true, data: { app_user_id: 'uid-1', stored: true, theta: {} } });
const mockSendFeedback = jest.fn().mockResolvedValue({ ok: true, data: { signal_id: 'sig-1' } });
jest.mock('@/lib/gharApi', () => ({
  getRecommendation: (...args: unknown[]) => mockGetRecommendation(...args),
  submitOnboarding: (...args: unknown[]) => mockSubmitOnboarding(...args),
  sendFeedback: (...args: unknown[]) => mockSendFeedback(...args),
}));

const router = require('expo-router').router;

beforeEach(() => {
  jest.clearAllMocks();
  mockSubmitOnboarding.mockResolvedValue({ ok: true, data: { app_user_id: 'uid-1', stored: true, theta: {} } });
  mockSendFeedback.mockResolvedValue({ ok: true, data: { signal_id: 'sig-1' } });
});
afterEach(cleanup);

describe('FinalDishSelection (render smoke + skippability)', () => {
  it('shows an error + retry (never fake dishes) when calibration mode is unreachable, and Finish/Skip is never disabled', async () => {
    mockGetRecommendation.mockResolvedValue({ ok: false, error: { code: 'NETWORK', message: 'unreachable' } });
    render(<FinalDishSelection />);

    await waitFor(() => expect(screen.getByText(/Couldn't load your dishes/i)).toBeTruthy());
    expect(screen.getByText('Retry')).toBeTruthy();
    // No hardcoded/placeholder dish should ever stand in as if it were a real recommendation.
    expect(screen.queryByText('Masala Dosa')).toBeNull();
    // Skippable per spec §6: with ZERO likes, the button still reads "Skip" and is enabled,
    // even while the grid itself is in an error state.
    expect(screen.getByText(/No problem — skip is always fine/i)).toBeTruthy();
    const button = screen.getByText(/Skip/);
    expect(button).toBeTruthy();

    fireEvent.press(button);
    await waitFor(() => expect(mockSubmitOnboarding).toHaveBeenCalledTimes(1));
    expect(mockSubmitOnboarding).toHaveBeenCalledWith('uid-1', expect.any(Object), true); // calibration_completed=true
    expect(router.replace).toHaveBeenCalledWith('/plan');
  });

  it('a tap on a live cell posts /v1/feedback with the calibration cell_role (never shown in the UI)', async () => {
    // Distinct names per slot -- real /v1/recommend calibration calls return different dishes
    // per slot, and a shared mock value across all 3 would make "Mysore Masala Dosa" ambiguous.
    const plate = (name: string, id: string, role: string, rank: number) => ({
      rank, plate_type: 'single', heroes: [name], hero_dish_ids: [id], support_carb: null,
      support_carb_dish_id: null, total_mins: 20, calories: 300, difficulty: 'Easy', tags: [],
      image_public_id: null, plate_score: 1 - rank * 0.1, why: 'x', explain: {}, cell_role: role,
    });
    mockGetRecommendation.mockImplementation(async (_uid: unknown, ctx: { slot: string }) => {
      const slot = ctx.slot;
      return {
        ok: true,
        data: {
          pull_id: 'p1', config_stamp: 'x', theta: {}, warnings: [],
          plates: [
            plate(`${slot} pos 1`, `${slot}-1`, 'expected_positive', 1),
            plate(`${slot} pos 2`, `${slot}-2`, 'expected_positive', 2),
            plate(`${slot} pos 3`, `${slot}-3`, 'expected_positive', 3),
            plate(slot === 'breakfast' ? 'Mysore Masala Dosa' : `${slot} neg 4`, `${slot}-4`, 'planted_negative', 4),
            plate(`${slot} neg 5`, `${slot}-5`, 'planted_negative', 5),
          ],
        },
      };
    });
    render(<FinalDishSelection />);

    await waitFor(() => expect(screen.getByText('Mysore Masala Dosa')).toBeTruthy());
    fireEvent.press(screen.getByText('Mysore Masala Dosa'));

    await waitFor(() => expect(mockSendFeedback).toHaveBeenCalledTimes(1));
    expect(mockSendFeedback).toHaveBeenCalledWith(expect.objectContaining({
      user_id: 'uid-1',
      event_source: 'calibration',
      dish_id: 'breakfast-4',
      slot: 'breakfast',
      payload: expect.objectContaining({ cell_role: 'planted_negative', tapped: true }),
    }));
    // The role itself is never rendered as visible text anywhere on screen.
    expect(screen.queryByText(/planted_negative|expected_positive/i)).toBeNull();
  });
});
