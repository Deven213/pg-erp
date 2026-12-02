/**
 * Role handling: backend role names → app role, routing to the right navigation tree, and the capability map
 * (which must never grant more than the backend allows).
 */
import { render, screen } from '@testing-library/react-native';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import '@/i18n';
import { apiRequest } from '@/api/client';
import { resolveRole } from '@/auth/authContract';
import { can, usesManagementApp, type Capability } from '@/auth/capabilities';
import { useSession } from '@/auth/session';
import { RootNavigator } from '@/navigation/RootNavigator';
import { ToastProvider } from '@/providers/ToastProvider';

jest.mock('@/api/client', () => ({ apiRequest: jest.fn(async () => []), configureAuthBridge: jest.fn() }));
jest.mock('@/auth/tokenStorage', () => ({
  tokenStorage: {
    getPropertyScope: jest.fn(async () => null),
    setPropertyScope: jest.fn(async () => undefined),
    getRefreshToken: jest.fn(async () => null),
    getRole: jest.fn(async () => null),
    setRefreshToken: jest.fn(),
    setRole: jest.fn(),
    clear: jest.fn(async () => undefined),
  },
}));

const loginData = (roles: unknown) => ({ access_token: 'a.b.c', refresh_token: 'r'.repeat(40), user: { roles } });
const CAPS: Capability[] = ['properties.view', 'properties.manage'];

describe('resolveRole (real role names from the roles table)', () => {
  it.each([
    [['owner'], 'owner'],
    [['manager'], 'manager'],
    [['Manager'], 'manager'],
    [['resident'], 'resident'],
    [['accountant'], 'unknown'],
    [['caretaker'], 'unknown'],
    [['super_admin'], 'unknown'],
    [[], 'unknown'],
  ])('%j → %s', (roles, expected) => {
    expect(resolveRole(loginData(roles), 'x.y.z')).toBe(expected);
  });

  it('picks the strongest supported role when a user holds several', () => {
    expect(resolveRole(loginData(['manager', 'owner']), 'x.y.z')).toBe('owner');
    expect(resolveRole(loginData(['resident', 'manager']), 'x.y.z')).toBe('manager');
    expect(resolveRole(loginData(['super_admin', 'manager']), 'x.y.z')).toBe('manager');
  });
});

describe('capabilities mirror the backend', () => {
  it('owner and manager both manage properties (backend MANAGE_ROLES); nobody else can', () => {
    for (const cap of CAPS) {
      expect(can('owner', cap)).toBe(true);
      expect(can('manager', cap)).toBe(true);
      expect(can('resident', cap)).toBe(false);
      expect(can('unknown', cap)).toBe(false);
    }
  });

  it('never gives a manager anything the owner does not have', () => {
    for (const cap of CAPS) expect(!can('manager', cap) || can('owner', cap)).toBe(true);
  });

  it('only owner and manager use the management navigation', () => {
    expect(usesManagementApp('owner')).toBe(true);
    expect(usesManagementApp('manager')).toBe(true);
    expect(usesManagementApp('resident')).toBe(false);
    expect(usesManagementApp('unknown')).toBe(false);
  });
});

describe('RootNavigator routes each role to one tree', () => {
  const metrics = { frame: { x: 0, y: 0, width: 390, height: 844 }, insets: { top: 0, left: 0, right: 0, bottom: 0 } };
  let qc: QueryClient;
  afterEach(() => qc?.clear());

  async function renderAs(role: 'owner' | 'manager' | 'resident' | 'unknown') {
    useSession.setState({ status: 'signedIn', role, tenantId: null, restore: jest.fn(async () => undefined) });
    qc = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
    return render(
      <SafeAreaProvider initialMetrics={metrics}>
        <QueryClientProvider client={qc}>
          <ToastProvider>
            <RootNavigator />
          </ToastProvider>
        </QueryClientProvider>
      </SafeAreaProvider>,
    );
  }

  it('owner → management app', async () => {
    await renderAs('owner');
    expect(await screen.findByTestId('owner-dashboard')).toBeTruthy();
  });

  it('manager → the same management app (not the unsupported screen)', async () => {
    await renderAs('manager');
    expect(await screen.findByTestId('owner-dashboard')).toBeTruthy();
    expect(screen.queryByTestId('unsupported-role')).toBeNull();
    expect(apiRequest).toHaveBeenCalled();
  });

  it('resident → resident app, never the management screens', async () => {
    await renderAs('resident');
    expect(screen.queryByTestId('owner-dashboard')).toBeNull();
    expect(screen.queryByTestId('unsupported-role')).toBeNull();
  });

  it('accountant, caretaker and super_admin (unmapped → unknown) → unsupported screen only', async () => {
    await renderAs('unknown');
    expect(await screen.findByTestId('unsupported-role')).toBeTruthy();
    expect(screen.queryByTestId('owner-dashboard')).toBeNull();
    expect(screen.getByText(/owners, managers and residents/)).toBeTruthy();
  });
});
