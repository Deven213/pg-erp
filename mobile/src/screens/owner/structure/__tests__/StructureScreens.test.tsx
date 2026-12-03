import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import { NavigationContainer } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import '@/i18n';
import { apiRequest } from '@/api/client';
import { useSession } from '@/auth/session';
import { useUiPreview } from '@/dev/uiPreview';
import type { OwnerStackParamList } from '@/navigation/types';
import { ToastProvider } from '@/providers/ToastProvider';
import { apiErrorFor } from '@/test-utils/apiResponses';
import { RoomScreen } from '../RoomScreen';
import { StructureFormScreen } from '../StructureFormScreen';
import { BuildingScreen, BuildingsScreen, FloorScreen } from '../StructureListScreens';

jest.mock('@/api/client', () => ({ apiRequest: jest.fn(), configureAuthBridge: jest.fn() }));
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

/*
 * In-memory backend with the new backend's record shapes (backend/app/modules/<name>/schemas.py *Out) and its
 * Phase A rules: v0.2 parent filters and room capacity (409 "Room is full."). `honourFilters = false` behaves
 * like a backend without v0.2, which ignores the filters and returns the whole business.
 */
const request = apiRequest as jest.Mock;
type Row = Record<string, unknown> & { id: string };
const P1 = 'p-1';
let tables: Record<string, Row[]> = {};
let posted: { url: string; body: Row }[] = [];
let honourFilters = true;
let nextId = 1;

const parentOf: Record<string, string> = { buildings: 'property_id', floors: 'building_id', rooms: 'floor_id', beds: 'room_id' };

function propertyOf(table: string, r: Row): string | undefined {
  if (table === 'buildings') return r.property_id as string;
  const parentTable = { floors: 'buildings', rooms: 'floors', beds: 'rooms' }[table]!;
  const parent = tables[parentTable]!.find((p) => p.id === r[parentOf[table]!]);
  return parent ? propertyOf(parentTable, parent) : undefined;
}

function backend() {
  request.mockImplementation(async (config: { method: string; url: string; params?: Record<string, string>; data?: Row }) => {
    const [, , , name, id] = config.url.split('/');
    const table = tables[name!];
    if (!table) throw new Error(`Undocumented call ${config.method} ${config.url}`);
    if (config.method === 'GET') {
      if (config.params?.id) return table.filter((r) => r.id === config.params?.id);
      const pid = config.params?.property_id;
      return table.filter((r) => !honourFilters || !pid || propertyOf(name!, r) === pid).map((r) => ({ ...r }));
    }
    if (config.method === 'POST') {
      const body = config.data as Row;
      posted.push({ url: config.url, body });
      const roomId = body.room_id as string | undefined;
      if (name === 'beds' && !body.id && roomId) {
        const room = tables.rooms!.find((r) => r.id === roomId)!;
        const used = tables.beds!.filter((b) => b.room_id === roomId).length;
        if (used >= (room.capacity as number))
          throw apiErrorFor(409, { success: false, message: 'Room is full.', errorMessage: `Room ${String(room.room_number)} is full: it has ${used} of ${String(room.capacity)} beds.`, data: null });
      }
      if (body.id) tables[name!] = table.map((r) => (r.id === body.id ? { ...r, ...body } : r));
      else table.push({ status: name === 'beds' ? 'available' : 'active', description: null, ...body, id: `${name}-${nextId++}` });
      return null;
    }
    if (config.method === 'DELETE') {
      tables[name!] = table.filter((r) => r.id !== id);
      return null;
    }
    throw new Error(`Undocumented call ${config.method} ${config.url}`);
  });
}

const metrics = { frame: { x: 0, y: 0, width: 390, height: 844 }, insets: { top: 0, left: 0, right: 0, bottom: 0 } };
const Stack = createNativeStackNavigator<OwnerStackParamList>();
let qc: QueryClient;

async function renderAt<K extends 'StructureBuildings' | 'StructureRoom' | 'StructureFloor'>(route: K, params: OwnerStackParamList[K]) {
  qc = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity }, mutations: { retry: false } } });
  return await render(
    <SafeAreaProvider initialMetrics={metrics}>
      <QueryClientProvider client={qc}>
        <ToastProvider>
          <NavigationContainer>
            <Stack.Navigator screenOptions={{ headerShown: false, animation: 'none' }} initialRouteName={route}>
              <Stack.Screen name="StructureBuildings" component={BuildingsScreen} initialParams={route === 'StructureBuildings' ? (params as never) : undefined} />
              <Stack.Screen name="StructureBuilding" component={BuildingScreen} />
              <Stack.Screen name="StructureFloor" component={FloorScreen} initialParams={route === 'StructureFloor' ? (params as never) : undefined} />
              <Stack.Screen name="StructureRoom" component={RoomScreen} initialParams={route === 'StructureRoom' ? (params as never) : undefined} />
              <Stack.Screen name="StructureForm" component={StructureFormScreen} />
            </Stack.Navigator>
          </NavigationContainer>
        </ToastProvider>
      </QueryClientProvider>
    </SafeAreaProvider>,
  );
}

const type = (testID: string, text: string) => fireEvent.changeText(screen.getByTestId(testID), text);
const save = async () => {
  await fireEvent.press(screen.getByTestId('structure-submit'));
};

/** A property with one 2-sharing room (₹6,500) holding one occupied bed, plus another property's records. */
function seeded() {
  tables = {
    properties: [],
    buildings: [
      { id: 'b-1', property_id: P1, building_name: 'Block A', building_code: 'A', total_floors: 2, description: null, status: 'active' },
      { id: 'b-x', property_id: 'p-other', building_name: 'Other Block', building_code: 'X', total_floors: 1, description: null, status: 'active' },
    ],
    floors: [
      { id: 'f-1', building_id: 'b-1', floor_number: 0, floor_name: 'Ground floor', total_rooms: 2 },
      { id: 'f-x', building_id: 'b-x', floor_number: 0, floor_name: 'Other floor', total_rooms: 1 },
    ],
    rooms: [
      { id: 'r-1', floor_id: 'f-1', room_number: '101', room_type: 'Non-AC', capacity: 2, monthly_rent: '6500.0000000000', description: null, status: 'active' },
      { id: 'r-x', floor_id: 'f-x', room_number: '999', room_type: 'AC', capacity: 1, monthly_rent: '9000', description: null, status: 'active' },
    ],
    beds: [
      { id: 'k-1', room_id: 'r-1', bed_number: '101-A', bed_type: 'Single', monthly_rent: '6500', status: 'occupied' },
      { id: 'k-x', room_id: 'r-x', bed_number: '999-A', bed_type: 'Single', monthly_rent: '9000', status: 'available' },
    ],
  };
}

beforeEach(() => {
  tables = { properties: [], buildings: [], floors: [], rooms: [], beds: [] };
  posted = [];
  honourFilters = true;
  nextId = 1;
  request.mockReset();
  backend();
  useSession.setState({ status: 'signedIn', role: 'owner', tenantId: 't-1' });
  useUiPreview.setState({ role: null });
});
afterEach(() => qc?.clear());

describe('Phase A: complete structure from the phone', () => {
  it('building → floor → room with sharing capacity → beds with per-bed rent → occupied/vacant view', async () => {
    await renderAt('StructureBuildings', { propertyId: P1 });
    expect(await screen.findByTestId('buildings-empty')).toBeTruthy();

    // Building
    await fireEvent.press(screen.getByTestId('add-building'));
    await type('field-name', 'Block A');
    await type('field-code', 'A');
    await type('field-totalFloors', '3');
    await save();
    expect(await screen.findByText('Block A')).toBeTruthy();
    expect(posted.at(-1)).toEqual({ url: '/api/v1/buildings', body: { property_id: P1, building_name: 'Block A', building_code: 'A', total_floors: 3, description: null } });

    // Floor: the first one defaults to the ground floor
    await fireEvent.press(screen.getByText('Block A'));
    await fireEvent.press(await screen.findByText('Add floor'));
    expect(screen.getByTestId('field-number').props.value).toBe('0');
    expect(screen.getByTestId('field-name').props.value).toBe('Ground floor');
    await type('field-totalRooms', '4');
    await save();
    await fireEvent.press(await screen.findByText('Ground floor'));

    // Room: 3-sharing, ₹6,500 default rent per bed
    await fireEvent.press(await screen.findByText('Add room'));
    await type('field-number', '101');
    await type('field-type', 'Non-AC');
    await fireEvent.press(screen.getByRole('radio', { name: '3-sharing' }));
    await type('field-rent', '6500');
    await save();
    expect(posted.at(-1)?.body).toMatchObject({ room_number: '101', room_type: 'Non-AC', capacity: 3, monthly_rent: '6500' });
    await fireEvent.press(await screen.findByText('101 · 3-sharing'));

    // Beds: rent and number are pre-filled from the room; each bed can have its own rent
    for (const [letter, rent] of [
      ['A', null],
      ['B', '7000'],
      ['C', null],
    ] as const) {
      await fireEvent.press(await screen.findByTestId('add-bed'));
      expect(screen.getByTestId('field-number').props.value).toBe(`101-${letter}`);
      expect(screen.getByTestId('field-rent').props.value).toBe('6500');
      if (letter === 'A') await type('field-type', 'Single');
      if (rent) await type('field-rent', rent);
      await save();
      expect(await screen.findByText(`101-${letter}`)).toBeTruthy();
    }
    const beds = posted.filter((p) => p.url === '/api/v1/beds').map((p) => p.body);
    expect(beds.map((b) => [b.bed_number, b.monthly_rent, b.bed_type])).toEqual([
      ['101-A', '6500', 'Single'],
      ['101-B', '7000', 'Single'],
      ['101-C', '6500', 'Single'],
    ]);
    expect(screen.getByText('Single · ₹7,000/month')).toBeTruthy();

    // Full room: no Add bed, an explanation instead (D2)
    expect(screen.getByTestId('room-full')).toBeTruthy();
    expect(screen.queryByTestId('add-bed')).toBeNull();


    // Mark one bed occupied → counts update
    await fireEvent.press(screen.getByText('101-B'));
    await fireEvent.press(await screen.findByRole('radio', { name: 'Occupied' }));
    await save();
    await waitFor(() => expect(screen.getByText('Occupied 1')).toBeTruthy());
    expect(screen.getByText('Available 2')).toBeTruthy();
  }, 60_000);
});

describe('room and bed rules', () => {
  beforeEach(seeded);

  it('shows only this property even when the backend ignores the v0.2 filters', async () => {
    honourFilters = false;
    await renderAt('StructureBuildings', { propertyId: P1 });
    expect(await screen.findByText('Block A')).toBeTruthy();
    expect(screen.queryByText('Other Block')).toBeNull();
    expect(screen.getByTestId('property-occupancy')).toHaveTextContent('1 occupied · 0 vacant · 1 beds');
    const gets = request.mock.calls.map(([c]) => c).filter((c) => c.method === 'GET' && !String(c.url).includes('/properties'));
    expect(gets.length).toBeGreaterThanOrEqual(4);
    expect(gets.every((c) => c.params?.property_id === P1)).toBe(true);
  });

  it('refuses to lower capacity below the bed count or change it while a bed is occupied', async () => {
    await renderAt('StructureRoom', { propertyId: P1, roomId: 'r-1' });
    await fireEvent.press(await screen.findByTestId('room-menu'));
    await fireEvent.press(await screen.findByTestId('room-menu-edit'));
    // r-1 has an occupied bed: the capacity field is read-only and explains why.
    expect(await screen.findByText("Sharing capacity can't change while a bed in this room is occupied.")).toBeTruthy();
    expect(screen.queryByRole('radio', { name: '4-sharing' })).toBeNull();
  });

  it('flags a capacity below the number of beds before anything is sent', async () => {
    tables.beds = [
      { id: 'k-1', room_id: 'r-1', bed_number: '101-A', bed_type: 'Single', monthly_rent: '6500', status: 'available' },
      { id: 'k-2', room_id: 'r-1', bed_number: '101-B', bed_type: 'Single', monthly_rent: '6500', status: 'available' },
    ];
    await renderAt('StructureRoom', { propertyId: P1, roomId: 'r-1' });
    await fireEvent.press(await screen.findByTestId('room-menu'));
    await fireEvent.press(await screen.findByTestId('room-menu-edit'));
    await type('field-capacity', '1');
    await save();
    expect(await screen.findByText('This room has 2 beds. Remove beds first, or choose at least 2.')).toBeTruthy();
    expect(posted).toEqual([]);
  });

  it("shows the server's message when the room filled up meanwhile", async () => {
    await renderAt('StructureRoom', { propertyId: P1, roomId: 'r-1' });
    await fireEvent.press(await screen.findByTestId('add-bed'));
    // Someone else takes the last slot before this save.
    tables.beds!.push({ id: 'k-9', room_id: 'r-1', bed_number: '101-Z', bed_type: 'Single', monthly_rent: '6500', status: 'available' });
    await save();
    expect(await screen.findByTestId('save-error')).toHaveTextContent('Room 101 is full: it has 2 of 2 beds.');
  });

  it('an occupied bed cannot be deleted', async () => {
    await renderAt('StructureRoom', { propertyId: P1, roomId: 'r-1' });
    await fireEvent.press(await screen.findByText('101-A'));
    expect(await screen.findByText('Free this bed (set it to Available) before deleting it.')).toBeTruthy();
    expect(screen.getByTestId('bed-delete')).toBeDisabled();
  });

  it('deletes an empty room from its menu and returns to the floor', async () => {
    tables.beds = [];
    await renderAt('StructureFloor', { propertyId: P1, floorId: 'f-1' });
    await fireEvent.press(await screen.findByText('101 · 2-sharing'));
    await fireEvent.press(await screen.findByTestId('room-menu'));
    await fireEvent.press(await screen.findByTestId('room-menu-delete'));
    await fireEvent.press(await screen.findByText('Delete'));
    expect(await screen.findByTestId('rooms-empty')).toBeTruthy();
    expect(request.mock.calls.some(([c]) => c.method === 'DELETE' && c.url === '/api/v1/rooms/r-1')).toBe(true);
  });
});

describe('roles', () => {
  beforeEach(seeded);

  it('a manager manages the structure like the owner', async () => {
    useSession.setState({ status: 'signedIn', role: 'manager', tenantId: 't-1' });
    await renderAt('StructureRoom', { propertyId: P1, roomId: 'r-1' });
    expect(await screen.findByTestId('add-bed')).toBeTruthy();
    expect(screen.getByTestId('room-menu')).toBeTruthy();
  });

  it('other roles see no add, edit or delete actions', async () => {
    useSession.setState({ status: 'signedIn', role: 'unknown', tenantId: 't-1' });
    await renderAt('StructureRoom', { propertyId: P1, roomId: 'r-1' });
    expect(await screen.findByText('101-A')).toBeTruthy();
    expect(screen.queryByTestId('add-bed')).toBeNull();
    expect(screen.queryByTestId('room-menu')).toBeNull();
  });

  it('the UI preview never calls the server for structure', async () => {
    useSession.setState({ status: 'signedOut', role: 'unknown', tenantId: null });
    useUiPreview.setState({ role: 'owner' });
    await renderAt('StructureBuildings', { propertyId: P1 });
    expect(await screen.findByTestId('structure-preview')).toBeTruthy();
    expect(request.mock.calls.filter(([c]) => String(c.url).includes('/buildings'))).toEqual([]);
  });
});
