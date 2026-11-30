import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';
import { Check, ChevronDown } from 'lucide-react-native';
import { useTranslation } from 'react-i18next';

import { colors, radius, spacing } from '@/theme';
import { AppText } from './AppText';
import { BottomSheet } from './BottomSheet';

export type SelectOption<T extends string> = { value: T; label: string; description?: string };

type SelectFieldProps<T extends string> = {
  label: string;
  value: T | '';
  options: SelectOption<T>[];
  onChange: (value: T) => void;
  placeholder?: string;
  required?: boolean;
  helperText?: string;
  /** i18n key or text. */
  error?: string;
  sheetTitle?: string;
  testID?: string;
};

/** Dropdown field: shows the chosen value and opens a bottom sheet of options (easy to use on Android). */
export function SelectField<T extends string>({ label, value, options, onChange, placeholder, required, helperText, error, sheetTitle, testID }: SelectFieldProps<T>) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const selected = options.find((o) => o.value === value);
  const errorText = error ? t(error, { defaultValue: error }) : undefined;

  return (
    <View style={styles.wrap}>
      <AppText variant="bodySmall" weight="medium" color={colors.ink2}>
        {label}
        {required ? <AppText variant="bodySmall" color={colors.red}> *</AppText> : null}
      </AppText>
      <Pressable
        testID={testID}
        accessibilityRole="button"
        accessibilityLabel={`${label}: ${selected?.label ?? placeholder ?? ''}`}
        accessibilityHint={t('common.selectHint')}
        accessibilityState={{ expanded: open }}
        onPress={() => setOpen(true)}
        style={({ pressed }) => [styles.box, errorText ? styles.error : null, pressed && { opacity: 0.85 }]}
      >
        <AppText color={selected ? colors.ink : colors.ink3} style={styles.flex} numberOfLines={1}>
          {selected?.label ?? placeholder}
        </AppText>
        <ChevronDown size={18} color={colors.ink2} />
      </Pressable>
      {errorText ? (
        <AppText variant="caption" color={colors.red} accessibilityLiveRegion="polite">
          {errorText}
        </AppText>
      ) : helperText ? (
        <AppText variant="caption" color={colors.ink2}>
          {helperText}
        </AppText>
      ) : null}

      <BottomSheet visible={open} onClose={() => setOpen(false)} title={sheetTitle ?? label}>
        <View style={styles.list} accessibilityRole="radiogroup">
          {options.map((o, i) => {
            const on = o.value === value;
            return (
              <Pressable
                key={o.value}
                testID={testID ? `${testID}-option-${i}` : undefined}
                accessibilityRole="radio"
                accessibilityState={{ checked: on }}
                accessibilityLabel={o.label}
                onPress={() => {
                  onChange(o.value);
                  setOpen(false);
                }}
                style={({ pressed }) => [styles.option, on && styles.optionOn, pressed && { backgroundColor: colors.slate50 }]}
              >
                <View style={styles.flex}>
                  <AppText weight={on ? 'semibold' : 'regular'}>{o.label}</AppText>
                  {o.description ? (
                    <AppText variant="caption" color={colors.ink2}>
                      {o.description}
                    </AppText>
                  ) : null}
                </View>
                {on ? <Check size={18} color={colors.brand} /> : null}
              </Pressable>
            );
          })}
        </View>
      </BottomSheet>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 6 },
  box: {
    minHeight: 50,
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    borderWidth: 1,
    borderColor: colors.slate100,
    borderRadius: radius.input,
    backgroundColor: colors.card,
    paddingHorizontal: spacing.md,
  },
  error: { borderColor: colors.red, borderWidth: 1.5 },
  flex: { flex: 1, minWidth: 0 },
  list: { gap: spacing.xs },
  option: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, minHeight: 52, paddingHorizontal: spacing.md, borderRadius: radius.input, borderWidth: 1, borderColor: 'transparent' },
  optionOn: { backgroundColor: colors.brandSoft, borderColor: colors.brandSoft },
});
