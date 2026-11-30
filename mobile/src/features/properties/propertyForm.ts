import { z } from 'zod';

import type { PropertyUpsert } from '@/api/types/models';
import { fieldRules } from '@/utils/validation';
import type { Property } from './propertyContract';
import { isTypeChoice, OTHER_TYPE, PROPERTY_TYPE_MAX, resolvePropertyType, splitPropertyType } from './propertyType';

/**
 * Add/Edit property form. Every field maps to a documented PropertyUpsert field; limits come from the spec.
 * property_type is chosen from a dropdown (stored as the label shown) or typed under "Other".
 * Not in the form: tenant_id (from the session) and status (no documented values; kept on edit).
 */
export const propertyFormSchema = z
  .object({
    name: fieldRules.requiredText(200),
    code: fieldRules.requiredText(50),
    typeChoice: z.string().refine(isTypeChoice, 'validation.selectOption'),
    typeOther: z.string().trim().max(PROPERTY_TYPE_MAX, 'validation.tooLong'),
    address: z.string().trim().min(1, 'validation.required'),
    city: fieldRules.requiredText(100),
    /** Chosen from the State dropdown. */
    state: z.string().trim().min(1, 'validation.selectOption').max(100, 'validation.tooLong'),
    /** Spec allows ≤10 chars; the app expects an Indian PIN code. */
    pincode: fieldRules.pincode(),
    description: z.string().trim(),
  })
  .superRefine((v, ctx) => {
    const msg = otherTypeError(v);
    if (msg) ctx.addIssue({ code: 'custom', path: ['typeOther'], message: msg });
  });

export type PropertyFormValues = z.input<typeof propertyFormSchema>;
export type PropertyFormOutput = z.output<typeof propertyFormSchema>;

/**
 * "Other" needs its own text. Exported because object-level checks only run once every field is valid,
 * so the form also calls this directly to show the error together with the others.
 */
export function otherTypeError(v: { typeChoice: string; typeOther: string }): string | null {
  return v.typeChoice === OTHER_TYPE && !v.typeOther.trim() ? 'validation.required' : null;
}

export const emptyPropertyForm: PropertyFormValues = { name: '', code: '', typeChoice: '', typeOther: '', address: '', city: '', state: '', pincode: '', description: '' };

export function formValuesFrom(p: Property): PropertyFormValues {
  return { name: p.name, code: p.code, ...splitPropertyType(p.type), address: p.address, city: p.city, state: p.state, pincode: p.pincode, description: p.description ?? '' };
}

/**
 * Builds the request body. On edit the full record is sent (whether POST-with-id does a full or partial
 * update is undocumented), keeping the stored tenant_id, status and image_url. image_url changes only when
 * the owner removed the server photo (→ null). Photos picked on the phone are never sent: there is no
 * upload endpoint and a device file path is not a usable URL.
 */
export function toPropertyUpsert(values: PropertyFormOutput, ctx: { tenantId: string; existing?: Property; removeServerPhoto?: boolean }): PropertyUpsert {
  const body: PropertyUpsert = {
    tenant_id: ctx.existing?.tenantId ?? ctx.tenantId,
    property_name: values.name,
    property_code: values.code,
    address: values.address,
    city: values.city,
    state: values.state,
    pincode: values.pincode,
    property_type: resolvePropertyType(values.typeChoice, values.typeOther),
    description: values.description ? values.description : null,
  };
  if (ctx.existing) {
    body.id = ctx.existing.id;
    body.image_url = ctx.removeServerPhoto ? null : ctx.existing.imageUrl;
    if (ctx.existing.status) body.status = ctx.existing.status;
  }
  return body;
}
