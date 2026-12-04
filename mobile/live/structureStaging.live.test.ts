/**
 * @jest-environment node
 *
 * LIVE check of the Phase A structure flow through the APP'S OWN CODE (API client, structure loader, form
 * schemas, request builders, capacity checks, permission map) against the backend in
 * mobile/.env.development.local (the staging service). Skipped unless PG_LIVE_STAGING=1, so the normal
 * `jest` run never touches the network.
 *
 * Uses ONLY the labelled development test accounts (backend/reports/local/dev-test-accounts.txt, git-ignored).
 * Every record it creates is named "ZZ DEV TEST …", belongs to "ZZ DEV TEST – Business A", and is deleted
 * (soft delete) in afterAll. Never prints credentials or tokens.
 *
 *   $env:PG_LIVE_STAGING='1'; node node_modules/jest/bin/jest.js live --runInBand
 */
import type { Bed, Room } from '@/features/structure/structureContract';
import type { BedFormValues } from '@/features/structure/structureForms';

declare const __dirname: string;

/* eslint-disable @typescript-eslint/no-require-imports -- Node built-ins (no @types/node in the app) and
   app modules that must load after the API URL is set below */
const { readFileSync } = require('fs') as { readFileSync: (path: string, encoding: 'utf8') => string };
const { resolve } = require('path') as { resolve: (...parts: string[]) => string };

// Node reuses kept-alive sockets that Render's proxy may already have closed (intermittent ECONNRESET).
// Fresh connections per request, in this Node test runner only; the app on a phone uses React Native networking.
const https = require('https') as { Agent: new (o: { keepAlive: boolean }) => unknown; globalAgent: unknown };
https.globalAgent = new https.Agent({ keepAlive: false });

const live = process.env.PG_LIVE_STAGING === '1';
const suite = live ? describe : describe.skip;

const DEV_ENV = resolve(__dirname, '..', '.env.development.local');
const ACCOUNTS = resolve(__dirname, '..', '..', 'backend', 'reports', 'local', 'dev-test-accounts.txt');
const STAGING_URL = 'https://pg-erp-api-v2.onrender.com';
const ACCOUNT_KEYS =['owner_a', 'manager_a', 'accountant_a', 'owner_b'] as const;
type AccountKey = (typeof ACCOUNT_KEYS)[number];

function must<T>(value: T | undefined, what: string): T {
  if (value === undefined) throw new Error(`${what} missing`);
  return value;
}

function devApiUrl(): string {
  const line = readFileSync(DEV_ENV, 'utf8')
    .split(/\r?\n/)
    .find((l) => l.startsWith('EXPO_PUBLIC_API_BASE_URL='));
  return must(line?.split('=')[1], 'EXPO_PUBLIC_API_BASE_URL in .env.development.local').trim();
}

function loadAccounts(): Record<string, { email: string; password: string }> {
  const out: Record<string, { email: string; password: string }> = {};
  for (const line of readFileSync(ACCOUNTS, 'utf8').split(/\r?\n/)) {
    const [key, kind, , , , , email, , password] = line.trim().split(/\s+/);
    if (key && kind === 'business' && email && password) out[key] = { email, password };
  }
  return out;
}

if (live) process.env.EXPO_PUBLIC_API_BASE_URL = devApiUrl();

const { env } = require('@/config/env') as typeof import('@/config/env');
const { configureAuthBridge } = require('@/api/client') as typeof import('@/api/client');
const { ApiError } = require('@/api/errors') as typeof import('@/api/errors');
const { authService } = require('@/api/services/auth') as typeof import('@/api/services/auth');
const { propertiesService, bedsService, tenantsService } = require('@/api/services/resources') as typeof import('@/api/services/resources');
const { parseTokenData, resolveRole, resolveTenantId } = require('@/auth/authContract') as typeof import('@/auth/authContract');
const { can } = require('@/auth/capabilities') as typeof import('@/auth/capabilities');
const api = require('@/features/structure/structureApi') as typeof import('@/features/structure/structureApi');
const f = require('@/features/structure/structureForms') as typeof import('@/features/structure/structureForms');
/* eslint-enable @typescript-eslint/no-require-imports */

type Session = { token: string; role: ReturnType<typeof resolveRole>; tenantId: string | null };
let current: string | null = null;
const as = (s: Session) => {
  current = s.token;
};

async function signIn(email: string, password: string): Promise<Session> {
  const data = await authService.login({ email, password }).catch((e: unknown) => {
    // Surface the transport cause (never the request body) when the network call itself fails.
    const cause = (e as { cause?: { code?: string; message?: string } }).cause;
    throw new Error(`sign-in failed: ${String(e)} ${cause?.code ?? ''} ${cause?.message ?? ''}`);
  });
  const { accessToken } = parseTokenData(data);
  return { token: accessToken, role: resolveRole(data, accessToken), tenantId: resolveTenantId(data, accessToken) };
}

/** Runs a call that must fail and returns its ApiError. */
async function failure(p: Promise<unknown>): Promise<InstanceType<typeof ApiError>> {
  try {
    await p;
  } catch (e) {
    if (e instanceof ApiError) return e;
    throw e;
  }
  throw new Error('expected the request to be refused');
}

suite('Phase A on staging through the app code', () => {
  const stamp = new Date().toISOString().replace(/\D/g, '').slice(8, 14);
  const sessions: Partial<Record<AccountKey, Session>> = {};
  const who = (key: AccountKey) => must(sessions[key], `session ${key}`);
  const created: { kind: 'property' | 'building' | 'floor' | 'room' | 'bed'; id: string }[] = [];
  let propertyId = '';

  const load = () => api.fetchPropertyStructure(propertyId);
  const room = async (): Promise<Room> => must((await load()).rooms[0], 'room');
  const beds = async (): Promise<Bed[]> => (await load()).beds;
  const addBed = async (values: BedFormValues) => {
    const r = await room();
    await api.saveStructure({ kind: 'bed', body: f.toBedUpsert(f.bedFormSchema.parse(values), r.id) });
    const added = (await beds()).find((b) => b.number === values.number);
    if (added) created.push({ kind: 'bed', id: added.id });
    return added;
  };

  beforeAll(async () => {
    // Safety: only ever run against the staging service, before any sign-in or write.
    if (env.apiBaseUrl !== STAGING_URL) throw new Error(`refusing to run: API is not the staging service (${env.apiBaseUrl})`);
    configureAuthBridge({
      getAccessToken: () => current,
      refreshAccessToken: () => Promise.reject(new Error('no refresh in this test')),
      onSessionExpired: () => undefined,
    });
    const acc = loadAccounts();
    for (const key of ACCOUNT_KEYS) {
      const a = must(acc[key], `account ${key}`);
      sessions[key] = await signIn(a.email, a.password);
    }
    // Safety: every account must belong to a labelled "ZZ DEV TEST" business, never a real one.
    for (const key of ACCOUNT_KEYS) {
      as(who(key));
      const own = (await tenantsService.list()) as unknown as { business_name?: string }[];
      if (own.length === 0 || own.some((t) => !t.business_name?.startsWith('ZZ DEV TEST'))) {
        throw new Error(`refusing to run: ${key} is not a ZZ DEV TEST account`);
      }
    }
    current = null;
  }, 180_000);

  afterAll(async () => {
    const owner = sessions.owner_a;
    if (!owner) return;
    as(owner);
    for (const { kind, id } of [...created].reverse()) {
      try {
        if (kind === 'bed') {
          const b = (await beds()).find((x) => x.id === id);
          if (b && b.status === 'occupied') {
            await api.saveStructure({ kind: 'bed', body: f.toBedUpsert(f.bedFormSchema.parse({ ...f.bedDefaults(b, await room(), []), status: 'available' }), b.roomId, b) });
          }
        }
        if (kind === 'property') await propertiesService.remove(id);
        else await api.removeStructure(kind, id);
      } catch {
        // keep cleaning the rest; leftovers are labelled ZZ DEV TEST and removed by the approved cleanup
      }
    }
    configureAuthBridge(null);
  }, 180_000);

  it('the development build talks to the staging backend', () => {
    expect(env.apiBaseUrl).toBe(STAGING_URL);
  });

  it('roles map to the right permissions', () => {
    expect(who('owner_a').role).toBe('owner');
    expect(who('manager_a').role).toBe('manager');
    expect(can(who('owner_a').role, 'properties.manage')).toBe(true);
    expect(can(who('manager_a').role, 'properties.manage')).toBe(true);
    expect(can(who('accountant_a').role, 'properties.manage')).toBe(false);
  });

  it('Owner: property → building → floor → 2-sharing room → beds at room rent', async () => {
    as(who('owner_a'));
    const p = await propertiesService.save({
      tenant_id: must(who('owner_a').tenantId ?? undefined, 'owner business'),
      property_name: `ZZ DEV TEST – App ${stamp}`,
      property_code: `ZZM-${stamp}`,
      address: 'Test address (development data)',
      city: 'Vadodara',
      state: 'Gujarat',
      pincode: '390001',
      property_type: 'Boys PG',
    });
    propertyId = (p as unknown as { id: string }).id;
    created.push({ kind: 'property', id: propertyId });

    await api.saveStructure({ kind: 'building', body: f.toBuildingUpsert(f.buildingFormSchema.parse({ name: 'ZZ DEV TEST Block', code: 'ZZ', totalFloors: '1', description: '' }), propertyId) });
    const building = must((await load()).buildings[0], 'building');
    created.push({ kind: 'building', id: building.id });

    await api.saveStructure({ kind: 'floor', body: f.toFloorUpsert(f.floorFormSchema.parse({ ...f.floorDefaults(undefined, []), totalRooms: '1' }), building.id) });
    const floor = must((await load()).floors[0], 'floor');
    created.push({ kind: 'floor', id: floor.id });
    expect(floor.name).toBe('Ground floor');

    await api.saveStructure({ kind: 'room', body: f.toRoomUpsert(f.roomFormSchema.parse({ number: 'Z1', type: 'Non-AC', capacity: '2', rent: '6000', description: '' }), floor.id) });
    const r = await room();
    created.push({ kind: 'room', id: r.id });
    expect(r).toMatchObject({ capacity: 2, monthlyRent: 6000 });

    // New bed: the form pre-fills the room rent and the next bed number.
    const first = f.bedDefaults(undefined, r, []);
    expect(first).toMatchObject({ number: 'Z1-A', rent: '6000' });
    const a = await addBed({ ...first, type: 'Single' }); // the first bed's type is typed in by the user
    expect(a?.monthlyRent).toBe(6000);
    const b = await addBed({ ...f.bedDefaults(undefined, await room(), await beds()), rent: '6500.50' });
    expect(b).toMatchObject({ number: 'Z1-B', type: 'Single', monthlyRent: 6500.5 });
    expect(f.bedCounts(await beds())).toEqual({ total: 2, occupied: 0, vacant: 2, other: 0 });
  }, 300_000);

  it('capacity: the app and the server both refuse a 3rd bed in a 2-sharing room', async () => {
    as(who('owner_a'));
    const r = await room();
    expect(f.canAddBed(r, await beds())).toBe(false);
    const full = await failure(bedsService.save(f.toBedUpsert(f.bedFormSchema.parse({ number: 'Z1-C', type: 'Single', rent: '6000', status: 'available' }), r.id)));
    expect(full.status).toBe(409);
    expect(full.serverMessage).toMatch(/full/i);
    expect(f.capacityProblem(r, await beds(), 1)).toBe('belowBeds');
    const low = await failure(api.saveStructure({ kind: 'room', body: f.toRoomUpsert(f.roomFormSchema.parse({ ...f.roomDefaults(r), capacity: '1' }), r.floorId, r) }));
    expect(low.status).toBe(409);
  }, 300_000);

  it('Manager: raises capacity, adds a bed, changes room rent without touching bed rents', async () => {
    as(who('manager_a'));
    let r = await room(); // the manager sees the owner's property
    expect(f.capacityProblem(r, await beds(), 3)).toBeNull();
    await api.saveStructure({ kind: 'room', body: f.toRoomUpsert(f.roomFormSchema.parse({ ...f.roomDefaults(r), capacity: '3' }), r.floorId, r) });
    r = await room();
    expect(r.capacity).toBe(3);
    const c = await addBed({ ...f.bedDefaults(undefined, r, await beds()), rent: '5500' });
    expect(c).toMatchObject({ number: 'Z1-C', monthlyRent: 5500 });

    await api.saveStructure({ kind: 'room', body: f.toRoomUpsert(f.roomFormSchema.parse({ ...f.roomDefaults(r), rent: '7000' }), r.floorId, r) });
    expect((await room()).monthlyRent).toBe(7000);
    expect((await beds()).map((x) => x.monthlyRent).sort()).toEqual([5500, 6000, 6500.5]);
  }, 300_000);

  it('occupied bed: capacity frozen, bed cannot be deleted', async () => {
    as(who('owner_a'));
    const r = await room();
    const b = must((await beds()).find((x) => x.number === 'Z1-B'), 'bed Z1-B');
    await api.saveStructure({ kind: 'bed', body: f.toBedUpsert(f.bedFormSchema.parse({ ...f.bedDefaults(b, r, []), status: 'occupied' }), r.id, b) });
    const now = await beds();
    expect(f.bedCounts(now)).toEqual({ total: 3, occupied: 1, vacant: 2, other: 0 });
    expect(f.capacityProblem(r, now, 4)).toBe('occupied');
    const frozen = await failure(api.saveStructure({ kind: 'room', body: f.toRoomUpsert(f.roomFormSchema.parse({ ...f.roomDefaults(r), capacity: '4' }), r.floorId, r) }));
    expect(frozen.status).toBe(409);
    const del = await failure(api.removeStructure('bed', b.id));
    expect(del.status).toBe(409);
    expect(del.serverMessage).toMatch(/free this bed/i);
  }, 300_000);

  it('Accountant is refused; another business sees nothing and cannot write', async () => {
    as(who('owner_a'));
    const r = await room();
    as(who('accountant_a'));
    expect((await failure(api.fetchPropertyStructure(propertyId))).status).toBe(403);
    as(who('owner_b'));
    expect(who('owner_b').tenantId).not.toBe(who('owner_a').tenantId);
    expect(await api.fetchPropertyStructure(propertyId)).toEqual({ buildings: [], floors: [], rooms: [], beds: [] });
    const write = await failure(bedsService.save(f.toBedUpsert(f.bedFormSchema.parse({ number: 'X', type: 'Single', rent: '1', status: 'available' }), r.id)));
    expect(write.status).toBe(404);
  }, 300_000);

  it('Manager deletes a free bed; Owner deletes the rest (in cleanup)', async () => {
    as(who('manager_a'));
    const c = must((await beds()).find((x) => x.number === 'Z1-C'), 'bed Z1-C');
    await api.removeStructure('bed', c.id);
    expect((await beds()).map((x) => x.number).sort()).toEqual(['Z1-A', 'Z1-B']);
  }, 300_000);
});
