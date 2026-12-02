/**
 * Contract test: real responses captured from the NEW FastAPI backend (backend/scripts/export_contract_samples.py,
 * sample data on an in-memory database) are fed through the app's own parsing code. This proves the app can talk
 * to the new backend before its API URL is switched. Regenerate the fixture whenever the backend changes.
 */
import { ApiError } from '@/api/errors';
import { isApiEnvelope } from '@/api/types/envelope';
import { parseTokenData, resolveRole, resolveTenantId } from '@/auth/authContract';
import { summarize } from '@/features/inventory/inventory';
import { parseProperty, parsePropertyList } from '@/features/properties/propertyContract';
import samples from '@/test-utils/newBackendResponses.json';

type Envelope = { success: boolean; message: string; errorMessage: string | null; data: any };
const s = samples as unknown as Record<string, Envelope>;

describe('new backend ↔ mobile contract', () => {
  it('every response uses the envelope the app expects', () => {
    for (const [key, value] of Object.entries(s)) {
      if (key.startsWith('_')) continue;
      expect(isApiEnvelope(value)).toBe(true);
    }
  });

  it('login and refresh responses give tokens, role and business', () => {
    for (const key of ['loginOwner', 'refresh']) {
      const data = s[key]!.data;
      const tokens = parseTokenData(data);
      expect(tokens.accessToken.split('.')).toHaveLength(3);
      expect(tokens.refreshToken!.length).toBeGreaterThanOrEqual(20);
      expect(resolveRole(data, tokens.accessToken)).toBe('owner');
      expect(resolveTenantId(data, tokens.accessToken)).toBe(data.user.tenant_id);
    }
  });

  it('documents a real gap: roles the app does not map yet', () => {
    // The database's real roles include manager and super_admin; the app only maps owner/resident today.
    const manager = s.loginManager!.data;
    const admin = s.loginSuperAdmin!.data;
    expect(resolveRole(manager, manager.access_token)).toBe('unknown');
    expect(resolveRole(admin, admin.access_token)).toBe('unknown');
  });

  it('property list, single property (?id=) and create responses parse', () => {
    const list = parsePropertyList(s.propertyList!.data);
    expect(list).toHaveLength(1);
    expect(list[0]).toMatchObject({ name: 'Sample Residency', code: 'SR-1', type: 'Boys PG', status: 'active' });
    const one = parseProperty(s.propertyGet!.data, list[0]!.id);
    expect(one.city).toBe('Vadodara');
    expect(parseProperty(s.propertyCreate!.data, list[0]!.id).id).toBe(list[0]!.id);
  });

  it('building/floor/room/bed lists feed the occupancy summary', () => {
    const summary = summarize({ buildings: s.buildings!.data, floors: s.floors!.data, rooms: s.rooms!.data, beds: s.beds!.data });
    const propertyId = s.propertyList!.data[0].id as string;
    expect(summary.total).toMatchObject({ buildings: 1, rooms: 1, beds: 2, occupied: 1, available: 1 });
    expect(summary.byProperty[propertyId]?.beds).toBe(2);
  });

  it('error responses map to the app error kinds and messages', () => {
    expect(s.noToken).toMatchObject({ success: false, message: 'Authentication required.' });
    expect(s.badToken).toMatchObject({ success: false, message: 'Authentication failed.' });
    expect(s.loginFailed!.errorMessage).toBe('Email or password is incorrect, or the account is inactive.');
    expect(s.validation).toMatchObject({ message: 'Request validation failed.', errorMessage: 'Please check the request data and try again.' });
    const blocked = new ApiError('business', { status: 409, serverMessage: s.propertyDeleteBlocked!.errorMessage! });
    expect(blocked.serverMessage).toBe('Remove its buildings first.');
  });
});
