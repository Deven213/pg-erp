/**
 * Property type choices.
 * The API (PropertyUpsert.property_type) is a free string of 1–50 characters with NO documented enum,
 * so the app stores the label exactly as shown ("Boys PG", "Girls PG", "Co-living PG") or the owner's own
 * text for "Other". Existing values that aren't one of the options (e.g. an older "Co-living") are shown
 * under Other with the stored text kept unchanged, never silently rewritten.
 */
export const PROPERTY_TYPE_OPTIONS = ['Boys PG', 'Girls PG', 'Co-living PG'] as const;
export const OTHER_TYPE = 'Other' as const;
export const PROPERTY_TYPE_CHOICES = [...PROPERTY_TYPE_OPTIONS, OTHER_TYPE] as const;
export type PropertyTypeChoice = (typeof PROPERTY_TYPE_CHOICES)[number];

export const PROPERTY_TYPE_MAX = 50;

export function isTypeChoice(v: string): v is PropertyTypeChoice {
  return (PROPERTY_TYPE_CHOICES as readonly string[]).includes(v);
}

/** Stored API value → form fields. */
export function splitPropertyType(stored: string): { typeChoice: PropertyTypeChoice | ''; typeOther: string } {
  const v = stored.trim();
  if ((PROPERTY_TYPE_OPTIONS as readonly string[]).includes(v)) return { typeChoice: v as PropertyTypeChoice, typeOther: '' };
  if (!v) return { typeChoice: '', typeOther: '' };
  return { typeChoice: OTHER_TYPE, typeOther: v };
}

/** Form fields → API value (trimmed). Returns '' when incomplete. */
export function resolvePropertyType(typeChoice: string, typeOther: string): string {
  if (typeChoice === OTHER_TYPE) return typeOther.trim();
  return isTypeChoice(typeChoice) ? typeChoice : '';
}
