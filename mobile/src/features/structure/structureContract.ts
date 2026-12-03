/**
 * Structure records (buildings, floors, rooms, beds) read out of API responses.
 *
 * Shapes confirmed against the new backend's typed responses (backend/app/modules/<name>/schemas.py: *Out) and
 * the recorded responses in test-utils/newBackendResponses.json: snake_case fields equal to the *Upsert request
 * fields plus id. Money arrives as a decimal string ("7500.50") or a number. Anything that doesn't fit becomes a
 * 'contract' error instead of partial data. This file is the only place that reads these records.
 */
import { ApiError } from '@/api/errors';
import { BED_STATUSES, type BedStatus } from '@/api/types/models';

export type Building = { id: string; propertyId: string; name: string; code: string; totalFloors: number; description: string | null; status: string };
export type Floor = { id: string; buildingId: string; number: number; name: string; totalRooms: number };
export type Room = {
  id: string;
  floorId: string;
  number: string;
  type: string;
  /** Sharing capacity: how many beds the room is configured for (2 → 2-sharing). */
  capacity: number;
  /** Default rent for new beds in this room (D1). Billing uses each bed's own rent. */
  monthlyRent: number;
  description: string | null;
  status: string;
};
export type Bed = { id: string; roomId: string; number: string; type: string; monthlyRent: number; status: BedStatus };

type Rec = Record<string, unknown>;
const asRecord = (v: unknown): Rec | null => (typeof v === 'object' && v !== null && !Array.isArray(v) ? (v as Rec) : null);
const str = (v: unknown): string | null => (typeof v === 'string' ? v : null);
const int = (v: unknown): number | null => (typeof v === 'number' && Number.isInteger(v) ? v : null);

/** "7500.50" | 7500.5 → 7500.5; anything else → null. */
export function money(v: unknown): number | null {
  const n = typeof v === 'number' ? v : typeof v === 'string' && v.trim() !== '' ? Number(v) : NaN;
  return Number.isFinite(n) ? n : null;
}

function need<T>(v: T | null): T {
  if (v === null) throw new ApiError('contract');
  return v;
}

export function toBuilding(raw: unknown): Building {
  const r = need(asRecord(raw));
  return {
    id: need(str(r.id)),
    propertyId: need(str(r.property_id)),
    name: need(str(r.building_name)),
    code: need(str(r.building_code)),
    totalFloors: need(int(r.total_floors)),
    description: str(r.description),
    status: str(r.status) ?? 'active',
  };
}

export function toFloor(raw: unknown): Floor {
  const r = need(asRecord(raw));
  return { id: need(str(r.id)), buildingId: need(str(r.building_id)), number: need(int(r.floor_number)), name: need(str(r.floor_name)), totalRooms: need(int(r.total_rooms)) };
}

export function toRoom(raw: unknown): Room {
  const r = need(asRecord(raw));
  return {
    id: need(str(r.id)),
    floorId: need(str(r.floor_id)),
    number: need(str(r.room_number)),
    type: need(str(r.room_type)),
    capacity: need(int(r.capacity)),
    monthlyRent: need(money(r.monthly_rent)),
    description: str(r.description),
    status: str(r.status) ?? 'active',
  };
}

export function toBed(raw: unknown): Bed {
  const r = need(asRecord(raw));
  const status = need(str(r.status));
  if (!(BED_STATUSES as readonly string[]).includes(status)) throw new ApiError('contract');
  return { id: need(str(r.id)), roomId: need(str(r.room_id)), number: need(str(r.bed_number)), type: need(str(r.bed_type)), monthlyRent: need(money(r.monthly_rent)), status: status as BedStatus };
}

export function parseList<T>(data: unknown, one: (raw: unknown) => T): T[] {
  if (!Array.isArray(data)) throw new ApiError('contract');
  return data.map(one);
}
