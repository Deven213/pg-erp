import { z } from 'zod';

import { BED_STATUSES, type BedUpsert, type BuildingUpsert, type FloorUpsert, type RoomUpsert } from '@/api/types/models';
import { fieldRules } from '@/utils/validation';
import type { Bed, Building, Floor, Room } from './structureContract';

/**
 * Add/Edit forms for buildings, floors, rooms and beds. Every field maps to a documented *Upsert field and its
 * limits (backend/app/modules/<name>/schemas.py). Text inputs hold strings; the schemas turn them into numbers.
 * On edit the full record is sent: the v0.1.0 body requires every required field even when an id is given.
 */
const whole = (max: number) =>
  z
    .string()
    .trim()
    .regex(/^\d{1,4}$/, 'validation.wholeNumber')
    .transform(Number)
    .pipe(z.number().max(max, 'validation.tooLarge'));
const amount = () =>
  z
    .string()
    .trim()
    .regex(/^\d{1,9}(\.\d{1,2})?$/, 'validation.amount');

/** Most PG rooms are 1- to 6-sharing; dormitories can go higher. */
export const MAX_CAPACITY = 20;
export const SHARING_PRESETS = ['1', '2', '3', '4', '5', '6'] as const;

export const buildingFormSchema = z.object({
  name: fieldRules.requiredText(100),
  code: fieldRules.requiredText(50),
  totalFloors: whole(200),
  description: z.string().trim(),
});
export const floorFormSchema = z.object({
  /** 0 = ground floor. Negative numbers (basements) are allowed by the API. */
  number: z
    .string()
    .trim()
    .regex(/^-?\d{1,3}$/, 'validation.wholeNumber')
    .transform(Number),
  name: fieldRules.requiredText(50),
  totalRooms: whole(500),
});
export const roomFormSchema = z.object({
  number: fieldRules.requiredText(30),
  type: fieldRules.requiredText(50),
  capacity: z
    .string()
    .trim()
    .regex(/^\d{1,2}$/, 'validation.capacity')
    .transform(Number)
    .pipe(z.number().min(1, 'validation.capacity').max(MAX_CAPACITY, 'validation.capacity')),
  rent: amount(),
  description: z.string().trim(),
});
export const bedFormSchema = z.object({
  number: fieldRules.requiredText(30),
  type: fieldRules.requiredText(50),
  rent: amount(),
  status: z.enum(BED_STATUSES),
});

export type BuildingFormValues = z.input<typeof buildingFormSchema>;
export type FloorFormValues = z.input<typeof floorFormSchema>;
export type RoomFormValues = z.input<typeof roomFormSchema>;
export type BedFormValues = z.input<typeof bedFormSchema>;

const blankToNull = (v: string) => (v.trim() ? v.trim() : null);

// ---- defaults ----

export const buildingDefaults = (b?: Building): BuildingFormValues =>
  b ? { name: b.name, code: b.code, totalFloors: String(b.totalFloors), description: b.description ?? '' } : { name: '', code: '', totalFloors: '', description: '' };

export function floorNameFor(n: number): string {
  return n === 0 ? 'Ground floor' : n < 0 ? `Basement ${-n}` : `Floor ${n}`;
}

/** A new floor is numbered one above the highest existing floor (0 = ground for the first one). */
export function floorDefaults(f: Floor | undefined, siblings: Floor[]): FloorFormValues {
  if (f) return { number: String(f.number), name: f.name, totalRooms: String(f.totalRooms) };
  const next = siblings.length ? Math.max(...siblings.map((s) => s.number)) + 1 : 0;
  return { number: String(next), name: floorNameFor(next), totalRooms: '' };
}

export const roomDefaults = (r?: Room): RoomFormValues =>
  r
    ? { number: r.number, type: r.type, capacity: String(r.capacity), rent: plainAmount(r.monthlyRent), description: r.description ?? '' }
    : { number: '', type: '', capacity: '2', rent: '', description: '' };

/** A new bed takes the room's rent as its default (D1); the number continues the room's lettering (101-A, 101-B…). */
export function bedDefaults(b: Bed | undefined, room: Room, siblings: Bed[]): BedFormValues {
  if (b) return { number: b.number, type: b.type, rent: plainAmount(b.monthlyRent), status: b.status };
  return { number: nextBedNumber(room.number, siblings), type: siblings.at(-1)?.type ?? '', rent: plainAmount(room.monthlyRent), status: 'available' };
}

export function nextBedNumber(roomNumber: string, siblings: Bed[]): string {
  const used = new Set(siblings.map((s) => s.number));
  for (let i = 0; i < 26; i += 1) {
    const candidate = `${roomNumber}-${String.fromCharCode(65 + i)}`;
    if (!used.has(candidate)) return candidate;
  }
  return '';
}

/** 6500 → "6500", 6500.5 → "6500.50" (what the amount field accepts). */
export function plainAmount(n: number): string {
  return Number.isInteger(n) ? String(n) : n.toFixed(2);
}

// ---- request bodies ----

type Out<S extends z.ZodTypeAny> = z.output<S>;

export function toBuildingUpsert(v: Out<typeof buildingFormSchema>, propertyId: string, existing?: Building): BuildingUpsert {
  return {
    ...(existing ? { id: existing.id, status: existing.status } : {}),
    property_id: existing?.propertyId ?? propertyId,
    building_name: v.name,
    building_code: v.code,
    total_floors: v.totalFloors,
    description: blankToNull(v.description),
  };
}

export function toFloorUpsert(v: Out<typeof floorFormSchema>, buildingId: string, existing?: Floor): FloorUpsert {
  return { ...(existing ? { id: existing.id } : {}), building_id: existing?.buildingId ?? buildingId, floor_number: v.number, floor_name: v.name, total_rooms: v.totalRooms };
}

export function toRoomUpsert(v: Out<typeof roomFormSchema>, floorId: string, existing?: Room): RoomUpsert {
  return {
    ...(existing ? { id: existing.id, status: existing.status } : {}),
    floor_id: existing?.floorId ?? floorId,
    room_number: v.number,
    room_type: v.type,
    capacity: v.capacity,
    monthly_rent: v.rent,
    description: blankToNull(v.description),
  };
}

export function toBedUpsert(v: Out<typeof bedFormSchema>, roomId: string, existing?: Bed): BedUpsert {
  return { ...(existing ? { id: existing.id } : {}), room_id: existing?.roomId ?? roomId, bed_number: v.number, bed_type: v.type, monthly_rent: v.rent, status: v.status };
}

// ---- occupancy and capacity ----

export type BedCounts = { total: number; occupied: number; vacant: number; other: number };

/** Vacant = available. Reserved, maintenance and inactive beds are neither occupied nor vacant. */
export function bedCounts(beds: Bed[]): BedCounts {
  const occupied = beds.filter((b) => b.status === 'occupied').length;
  const vacant = beds.filter((b) => b.status === 'available').length;
  return { total: beds.length, occupied, vacant, other: beds.length - occupied - vacant };
}

/** Mirrors the backend (D2): beds never exceed sharing capacity. */
export const canAddBed = (room: Room, beds: Bed[]) => beds.length < room.capacity;

/** Mirrors the backend (D2): capacity is frozen while any bed is occupied, and can't go below the bed count. */
export function capacityProblem(room: Room | undefined, beds: Bed[], next: number): 'occupied' | 'belowBeds' | null {
  if (!room || next === room.capacity) return null;
  if (beds.some((b) => b.status === 'occupied')) return 'occupied';
  if (next < beds.length) return 'belowBeds';
  return null;
}
