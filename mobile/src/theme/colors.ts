/**
/**
 * Colour tokens: Deep Teal (brand) + Coral (secondary) + Apricot (accent) on a cool mist background.
 * Roles: `brand` = primary actions, active tab, hero card · `secondary` = links, icons, progress ·
 * `accent` = sparing highlights · `onBrand*` = text and marks on brand-coloured surfaces.
 */
export type ColorTokens = {
  brand: string;
  brand2: string;
  brandSoft: string;
  secondary: string;
  secondarySoft: string;
  accent: string;
  accentDark: string;
  accentSoft: string;
  ink: string;
  ink2: string;
  ink3: string;
  background: string;
  card: string;
  stroke: string;
  hairline: string;
  slate50: string;
  slate100: string;
  green: string;
  green50: string;
  amber: string;
  amber50: string;
  red: string;
  red50: string;
  violet: string;
  violet50: string;
  teal: string;
  teal50: string;
  whatsapp: string;
  disabled: string;
  scrim: string;
  white: string;
  onBrandMuted: string;
  onBrandSoft: string;
  heroAvailable: string;
  heroMaintenance: string;
  successOnDark: string;
};

export type ColorName = keyof ColorTokens;

/** PG ERP palette: Deep Teal + Coral + Apricot (chosen 27 Nov 2026). */
export const colors: ColorTokens = {
  brand: '#0E4A52',
  brand2: '#17616B',
  brandSoft: '#DFEDEE',
  secondary: '#B9473A',
  secondarySoft: '#FBE7E2',
  accent: '#F0B27A',
  accentDark: '#8C511F',
  accentSoft: '#FDF0E1',
  ink: '#15282B',
  ink2: '#5B6B6E',
  ink3: '#9AA7A9',
  background: '#F2F5F3',
  card: '#FFFFFF',
  stroke: '#DCE5E3',
  hairline: '#E7EEEC',
  slate50: '#EAF0EE',
  slate100: '#DAE4E2',
  green: '#2F7D55',
  green50: '#E5F1EA',
  amber: '#A35E12',
  amber50: '#FBEEDB',
  red: '#B4362B',
  red50: '#F9E6E3',
  violet: '#5B4B8A',
  violet50: '#ECE9F4',
  teal: '#2E6F73',
  teal50: '#E2EEEE',
  whatsapp: '#1DA851',
  disabled: '#C4CFCD',
  scrim: 'rgba(8, 30, 33, 0.5)',
  white: '#FFFFFF',
  onBrandMuted: '#A8CFD3',
  onBrandSoft: '#D8ECEE',
  heroAvailable: '#9BE0B8',
  heroMaintenance: '#F7D58B',
  successOnDark: '#7FDDA8',
};

type ToneColors = { fg: string; bg: string };
export type Tone = 'success' | 'warning' | 'danger' | 'info' | 'neutral' | 'brand' | 'accent' | 'violet' | 'teal';

export function buildTones(c: ColorTokens): Record<Tone, ToneColors> {
  return {
    success: { fg: c.green, bg: c.green50 },
    warning: { fg: c.amber, bg: c.amber50 },
    danger: { fg: c.red, bg: c.red50 },
    info: { fg: c.secondary, bg: c.secondarySoft },
    neutral: { fg: c.ink2, bg: c.slate50 },
    brand: { fg: c.white, bg: c.brand },
    accent: { fg: c.accentDark, bg: c.accentSoft },
    violet: { fg: c.violet, bg: c.violet50 },
    teal: { fg: c.teal, bg: c.teal50 },
  };
}

/** Semantic tones used by badges, banners, icon tiles and state views. */
export const tones: Record<Tone, ToneColors> = buildTones(colors);

/** Bed status → tone. Values match BedUpsert.status. */
export const bedStatusTone = {
  available: 'success',
  reserved: 'accent',
  occupied: 'brand',
  maintenance: 'warning',
  inactive: 'neutral',
} as const satisfies Record<string, Tone>;

/** Accent pairs for initials tiles. */
export const accentPairs: { bg: string; fg: string }[] = [
      { bg: '#DFEDEE', fg: '#0E4A52' },
      { bg: '#FBE7E2', fg: '#A13D31' },
      { bg: '#FDF0E1', fg: '#94571F' },
      { bg: '#E6ECF5', fg: '#3B5583' },
      { bg: '#E7F1E7', fg: '#3D6B44' },
      { bg: '#F1E8F1', fg: '#6E4A72' },
];

/** Deterministic accent for an entity's initials tile (properties, people). */
export function accentFor(key: string): { bg: string; fg: string } {
  let h = 0;
  for (let i = 0; i < key.length; i += 1) h = (h * 31 + key.charCodeAt(i)) >>> 0;
  return accentPairs[h % accentPairs.length]!;
}
