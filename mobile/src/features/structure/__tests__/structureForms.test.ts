import { ApiError } from '@/api/errors';
import { bedsService, buildingsService, floorsService, roomsService } from '@/api/services/resources';
import { fetchPropertyStructure, scopeToProperty } from '../structureApi';
import { money, toBed, toRoom, type Bed, type Room } from '../structureContract';
import {
  bedCounts,
  bedDefaults,
  bedFormSchema,
  canAddBed,
  capacityProblem,
  floorDefaults,
  nextBedNumber,
  roomFormSchema,
  toBedUpsert,
  toRoomUpsert,
} from '../structureForms';

jest.mock('@/api/services/resources', () => ({
  buildingsService: { list: jest.fn() },
  floorsService: { list: jest.fn() },
  roomsService: { list: jest.fn() },
  bedsService: { list: jest.fn() },
}));

const room = (extra: Partial<Room> = {}): Room => ({ id: 'r-1', floorId: 'f-1', number: '101', type: 'Non-AC', capacity: 3, monthlyRent: 6500, description: null, status: 'active', ...extra });
const bed = (n: string, status: Bed['status'] = 'available', extra: Partial<Bed> = {}): Bed => ({ id: `k-${n}`, roomId: 'r-1', number: `101-${n}`, type: 'Single', monthlyRent: 6500, status, ...extra });

describe('room sharing capacity (D2)', () => {
  it('accepts 1 to 20 beds only', () => {
    const base = { number: '101', type: 'AC', rent: '6500', description: '' };
    expect(roomFormSchema.safeParse({ ...base, capacity: '3' }).success).toBe(true);
    expect(roomFormSchema.safeParse({ ...base, capacity: '0' }).success).toBe(false);
    expect(roomFormSchema.safeParse({ ...base, capacity: '21' }).success).toBe(false);
    expect(roomFormSchema.safeParse({ ...base, capacity: 'two' }).success).toBe(false);
  });

  it('a room takes beds only up to its capacity', () => {
    expect(canAddBed(room({ capacity: 2 }), [bed('A')])).toBe(true);
    expect(canAddBed(room({ capacity: 2 }), [bed('A'), bed('B')])).toBe(false);
  });

  it('capacity cannot drop below the bed count or change while a bed is occupied', () => {
    const r = room({ capacity: 3 });
    expect(capacityProblem(r, [bed('A'), bed('B')], 3)).toBeNull(); // unchanged
    expect(capacityProblem(r, [bed('A'), bed('B')], 2)).toBeNull();
    expect(capacityProblem(r, [bed('A'), bed('B')], 1)).toBe('belowBeds');
    expect(capacityProblem(r, [bed('A', 'occupied')], 4)).toBe('occupied');
    expect(capacityProblem(undefined, [], 4)).toBeNull(); // new room
  });
});

describe('per-bed rent (D1)', () => {
  it('a new bed takes the room rent and the next free letter', () => {
    const v = bedDefaults(undefined, room({ monthlyRent: 7250.5 }), [bed('A'), bed('C')]);
    expect(v).toEqual({ number: '101-B', type: 'Single', rent: '7250.50', status: 'available' });
    expect(nextBedNumber('G2', [])).toBe('G2-A');
  });

  it('an existing bed keeps its own rent', () => {
    expect(bedDefaults(bed('A', 'occupied', { monthlyRent: 5000 }), room(), []).rent).toBe('5000');
  });

  it('rent must be a rupee amount with at most 2 decimals', () => {
    const base = { number: '101-A', type: 'Single', status: 'available' };
    expect(bedFormSchema.safeParse({ ...base, rent: '6500' }).success).toBe(true);
    expect(bedFormSchema.safeParse({ ...base, rent: '6500.75' }).success).toBe(true);
    expect(bedFormSchema.safeParse({ ...base, rent: '6,500' }).success).toBe(false);
    expect(bedFormSchema.safeParse({ ...base, rent: '-1' }).success).toBe(false);
    expect(bedFormSchema.safeParse({ ...base, rent: '6500', status: 'broken' }).success).toBe(false);
  });
});

describe('request bodies', () => {
  it('edits send the full record with its id (the v0.1.0 body requires every field)', () => {
    const v = roomFormSchema.parse({ number: '102', type: 'AC', capacity: '4', rent: '7000', description: '' });
    expect(toRoomUpsert(v, 'ignored', room())).toEqual({ id: 'r-1', status: 'active', floor_id: 'f-1', room_number: '102', room_type: 'AC', capacity: 4, monthly_rent: '7000', description: null });
    const b = bedFormSchema.parse({ number: '101-A', type: 'Single', rent: '6000', status: 'occupied' });
    expect(toBedUpsert(b, 'r-9')).toEqual({ room_id: 'r-9', bed_number: '101-A', bed_type: 'Single', monthly_rent: '6000', status: 'occupied' });
  });

  it('the first floor of a building is the ground floor; later ones count up', () => {
    expect(floorDefaults(undefined, [])).toEqual({ number: '0', name: 'Ground floor', totalRooms: '' });
    expect(floorDefaults(undefined, [{ id: 'f', buildingId: 'b', number: 2, name: 'Floor 2', totalRooms: 4 }]).number).toBe('3');
  });
});

describe('occupancy', () => {
  it('counts occupied and vacant (available) beds; other statuses are neither', () => {
    expect(bedCounts([bed('A', 'occupied'), bed('B'), bed('C', 'maintenance'), bed('D', 'reserved')])).toEqual({ total: 4, occupied: 1, vacant: 1, other: 2 });
  });
});

describe('response contract', () => {
  it('reads money as a decimal string or a number', () => {
    expect(money('8000.0000000000')).toBe(8000);
    expect(money(6500.5)).toBe(6500.5);
    expect(money('abc')).toBeNull();
    expect(toRoom({ id: 'r', floor_id: 'f', room_number: '1', room_type: 'AC', capacity: 2, monthly_rent: '8000.0000000000', description: null, status: 'active' }).monthlyRent).toBe(8000);
  });

  it('rejects records it cannot trust', () => {
    expect(() => toBed({ id: 'k', room_id: 'r', bed_number: '1', bed_type: 'S', monthly_rent: '1', status: 'broken' })).toThrow(ApiError);
    expect(() => toRoom({ id: 'r', floor_id: 'f', room_number: '1', room_type: 'AC', capacity: '2', monthly_rent: 1 })).toThrow(ApiError);
  });
});

describe('fetching one property', () => {
  const rows = {
    buildings: [
      { id: 'b-1', property_id: 'p-1', building_name: 'A', building_code: 'A', total_floors: 1, description: null, status: 'active' },
      { id: 'b-2', property_id: 'p-2', building_name: 'B', building_code: 'B', total_floors: 1, description: null, status: 'active' },
    ],
    floors: [
      { id: 'f-1', building_id: 'b-1', floor_number: 0, floor_name: 'Ground floor', total_rooms: 1 },
      { id: 'f-2', building_id: 'b-2', floor_number: 0, floor_name: 'Ground floor', total_rooms: 1 },
    ],
    rooms: [
      { id: 'r-1', floor_id: 'f-1', room_number: '1', room_type: 'AC', capacity: 2, monthly_rent: '5000', description: null, status: 'active' },
      { id: 'r-2', floor_id: 'f-2', room_number: '1', room_type: 'AC', capacity: 2, monthly_rent: '5000', description: null, status: 'active' },
    ],
    beds: [
      { id: 'k-1', room_id: 'r-1', bed_number: '1-A', bed_type: 'S', monthly_rent: '5000', status: 'occupied' },
      { id: 'k-2', room_id: 'r-2', bed_number: '1-A', bed_type: 'S', monthly_rent: '5000', status: 'available' },
    ],
  };

  it('sends the v0.2 property filter and still filters on the phone when a backend ignores it', async () => {
    (buildingsService.list as jest.Mock).mockResolvedValue(rows.buildings);
    (floorsService.list as jest.Mock).mockResolvedValue(rows.floors);
    (roomsService.list as jest.Mock).mockResolvedValue(rows.rooms);
    (bedsService.list as jest.Mock).mockResolvedValue(rows.beds);
    const s = await fetchPropertyStructure('p-1');
    for (const svc of [buildingsService, floorsService, roomsService, bedsService]) expect(svc.list).toHaveBeenCalledWith({ property_id: 'p-1' });
    expect(s.buildings.map((b) => b.id)).toEqual(['b-1']);
    expect(s.floors.map((f) => f.id)).toEqual(['f-1']);
    expect(s.rooms.map((r) => r.id)).toEqual(['r-1']);
    expect(s.beds.map((b) => b.id)).toEqual(['k-1']);
  });

  it('drops orphans whose parent is not in the property', () => {
    const s = scopeToProperty('p-1', { buildings: [], floors: [], rooms: [room()], beds: [bed('A')] });
    expect(s).toEqual({ buildings: [], floors: [], rooms: [], beds: [] });
  });
});
