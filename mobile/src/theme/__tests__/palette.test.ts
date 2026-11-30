import { colors } from '../colors';

/** WCAG relative luminance / contrast ratio. */
function lum(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!;
}
const contrast = (a: string, b: string) => {
  const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m);
  return (x! + 0.05) / (y! + 0.05);
};

describe('palette (Deep Teal + Coral + Apricot)', () => {
  it('keeps text readable (WCAG AA)', () => {
    expect(contrast(colors.ink, colors.background)).toBeGreaterThanOrEqual(7);
    expect(contrast(colors.ink2, colors.card)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(colors.ink2, colors.background)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(colors.secondary, colors.card)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(colors.white, colors.brand)).toBeGreaterThanOrEqual(7);
    expect(contrast(colors.accentDark, colors.accentSoft)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(colors.onBrandMuted, colors.brand)).toBeGreaterThanOrEqual(4.5);
  });
});
