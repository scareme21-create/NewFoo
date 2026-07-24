/**
 * Shared multi-select pill group for onboarding follow-ups (Screens 3–5).
 * Selected = near-black fill, matching the screen selection convention.
 *
 * Exclusivity (e.g. a "None"/"Any" option) is the caller's concern: pass an
 * onToggle that clears the others. This component just renders and reports taps.
 */
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { useTheme } from '@/theme';

export type ChipOption = { value: string; label: string };

export function ChipGroup({
  options,
  selected,
  onToggle,
}: {
  options: ChipOption[];
  selected: string[];
  onToggle: (value: string) => void;
}) {
  const t = useTheme();
  return (
    <View style={styles.chips}>
      {options.map((opt) => {
        const on = selected.includes(opt.value);
        return (
          <Pressable
            key={opt.value}
            onPress={() => onToggle(opt.value)}
            style={({ pressed }) => [
              styles.chip,
              {
                backgroundColor: on ? t.colors.selected : t.colors.surface,
                borderColor: on ? t.colors.selected : t.colors.border,
                opacity: pressed ? 0.9 : 1,
              },
            ]}>
            <Text
              numberOfLines={1}
              style={[styles.chipLabel, { color: on ? t.colors.onSelected : t.colors.text, fontFamily: on ? t.fonts.bodySemiBold : t.fonts.body }]}>
              {opt.label}
            </Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  chips: { flexDirection: 'row', flexWrap: 'wrap' },
  chip: { borderRadius: 22, borderWidth: 1, paddingVertical: 10, paddingHorizontal: 16, marginRight: 10, marginBottom: 10 },
  chipLabel: { fontSize: 14, lineHeight: 18 },
});
