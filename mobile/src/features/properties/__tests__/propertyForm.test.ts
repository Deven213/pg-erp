import type { Property } from '../propertyContract';
import { emptyPropertyForm, formValuesFrom, otherTypeError, propertyFormSchema, toPropertyUpsert } from '../propertyForm';

const valid = {
  name: '  Sunrise Test PG ',
  code: 'STP-1',
  typeChoice: 'Boys PG',
  typeOther: '',
  address: '14 Test Society',
  city: 'Vadodara',
  state: 'Gujarat',
  pincode: '390007',
  description: '',
};

const existing: Property = {
  id: 'p-1',
  tenantId: 't-owner',
  name: 'Old',
  code: 'OLD',
  address: 'a',
  city: 'c',
  state: 's',
  pincode: '390001',
  type: 'Co-living',
  description: 'Notes',
  imageUrl: 'https://example.com/x.jpg',
  status: 'inactive',
};

describe('property form validation', () => {
  it('requires every PropertyUpsert required field, including a property type choice', () => {
    const r = propertyFormSchema.safeParse(emptyPropertyForm);
    expect(r.success).toBe(false);
    const issues = r.error!.issues.map((i) => [i.path[0], i.message]);
    expect(issues).toEqual(expect.arrayContaining([['name', 'validation.required'], ['code', 'validation.required'], ['typeChoice', 'validation.selectOption'], ['address', 'validation.required']]));
    expect(issues.map((i) => i[0])).not.toContain('description');
  });

  it('only accepts the dropdown options', () => {
    expect(propertyFormSchema.safeParse({ ...valid, typeChoice: 'Hostel' }).success).toBe(false);
    for (const c of ['Boys PG', 'Girls PG', 'Co-living PG']) expect(propertyFormSchema.safeParse({ ...valid, typeChoice: c }).success).toBe(true);
  });

  it('requires text when Other is chosen, up to 50 characters', () => {
    expect(otherTypeError({ typeChoice: 'Other', typeOther: '  ' })).toBe('validation.required');
    expect(otherTypeError({ typeChoice: 'Boys PG', typeOther: '' })).toBeNull();
    const r = propertyFormSchema.safeParse({ ...valid, typeChoice: 'Other', typeOther: '' });
    expect(r.error!.issues).toEqual([expect.objectContaining({ path: ['typeOther'], message: 'validation.required' })]);
    expect(propertyFormSchema.safeParse({ ...valid, typeChoice: 'Other', typeOther: 'x'.repeat(51) }).success).toBe(false);
    expect(propertyFormSchema.safeParse({ ...valid, typeChoice: 'Other', typeOther: 'Students hostel' }).success).toBe(true);
  });

  it('enforces spec length limits', () => {
    const r = propertyFormSchema.safeParse({ ...valid, name: 'x'.repeat(201), code: 'x'.repeat(51), city: 'x'.repeat(101) });
    expect(r.error!.issues.map((i) => [i.path[0], i.message])).toEqual(
      expect.arrayContaining([
        ['name', 'validation.tooLong'],
        ['code', 'validation.tooLong'],
        ['city', 'validation.tooLong'],
      ]),
    );
  });

  it('checks the PIN code', () => {
    expect(propertyFormSchema.safeParse({ ...valid, pincode: '012345' }).success).toBe(false);
    expect(propertyFormSchema.safeParse(valid).success).toBe(true);
  });
});

describe('form values and request body', () => {
  it('shows a stored type that is not an option under Other, unchanged', () => {
    expect(formValuesFrom(existing)).toMatchObject({ typeChoice: 'Other', typeOther: 'Co-living' });
    expect(formValuesFrom({ ...existing, type: 'Girls PG' })).toMatchObject({ typeChoice: 'Girls PG', typeOther: '' });
  });

  it('builds a create body with the chosen label and no id/status/image', () => {
    const body = toPropertyUpsert(propertyFormSchema.parse(valid), { tenantId: 't-owner' });
    expect(body).toEqual({
      tenant_id: 't-owner',
      property_name: 'Sunrise Test PG',
      property_code: 'STP-1',
      address: '14 Test Society',
      city: 'Vadodara',
      state: 'Gujarat',
      pincode: '390007',
      property_type: 'Boys PG',
      description: null,
    });
  });

  it('sends the Other text as the property type', () => {
    const body = toPropertyUpsert(propertyFormSchema.parse({ ...valid, typeChoice: 'Other', typeOther: ' Students hostel ' }), { tenantId: 't' });
    expect(body.property_type).toBe('Students hostel');
  });

  it('keeps id, tenant, status and image when editing unrelated details', () => {
    const body = toPropertyUpsert(propertyFormSchema.parse(formValuesFrom(existing)), { tenantId: 'other', existing });
    expect(body).toMatchObject({ id: 'p-1', tenant_id: 't-owner', status: 'inactive', image_url: 'https://example.com/x.jpg', description: 'Notes', property_type: 'Co-living' });
  });

  it('clears image_url only when the owner removed the server photo', () => {
    const body = toPropertyUpsert(propertyFormSchema.parse(formValuesFrom(existing)), { tenantId: 't', existing, removeServerPhoto: true });
    expect(body.image_url).toBeNull();
  });
});
