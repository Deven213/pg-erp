import { Pressable, StyleSheet, View } from 'react-native';
import { useTranslation } from 'react-i18next';

import { AppText } from '@/components/common/AppText';
import { colors, radius, spacing } from '@/theme';

type Props = {
  steps: string[];
  current: number;
  /** Highest step the owner may jump to (visited steps, or all steps when editing). */
  reachable: number;
  onSelect: (index: number) => void;
};

/** "Step 2 of 4 · Location" with a segmented progress bar. Visited steps can be tapped to go back. */
export function FormSteps({ steps, current, reachable, onSelect }: Props) {
  const { t } = useTranslation();
  return (
    <View style={styles.wrap} testID="form-steps">
      <View style={styles.head}>
        <AppText variant="caption" color={colors.ink2}>
          {t('propertyForm.stepOf', { n: current + 1, total: steps.length })}
        </AppText>
        <AppText variant="bodySmall" weight="semibold" numberOfLines={1} style={styles.flex} align="right">
          {steps[current]}
        </AppText>
      </View>
      <View style={styles.bars} accessibilityRole="tablist">
        {steps.map((name, i) => {
          const can = i <= reachable && i !== current;
          return (
            <Pressable
              key={name}
              accessibilityRole="tab"
              accessibilityLabel={t('propertyForm.goToStep', { n: i + 1, name })}
              accessibilityState={{ selected: i === current, disabled: !can }}
              disabled={!can}
              onPress={() => onSelect(i)}
              hitSlop={{ top: 12, bottom: 12 }}
              style={styles.barHit}
              testID={`form-step-${i}`}
            >
              <View style={[styles.bar, i < current || i === current ? styles.barDone : i <= reachable ? styles.barReachable : null]} />
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm },
  head: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  flex: { flex: 1 },
  bars: { flexDirection: 'row', gap: 6 },
  barHit: { flex: 1, paddingVertical: 4 },
  bar: { height: 5, borderRadius: radius.pill, backgroundColor: colors.slate100 },
  barDone: { backgroundColor: colors.brand },
  barReachable: { backgroundColor: colors.brandSoft },
});
