/**
 * Structure data access: one property's buildings → floors → rooms → beds.
 *
 * Sends the contract v0.2 parent filters (property_id) so a v0.2 backend returns only this property's records,
 * and ALWAYS filters again on the phone by walking the parent ids. A backend without v0.2 (the old live
 * backend, or a staging deploy that predates it) ignores unknown query parameters and returns the whole
 * business, so the result is correct either way.
 */
import { bedsService, buildingsService, floorsService, roomsService } from '@/api/services/resources';
import type { BedUpsert, BuildingUpsert, FloorUpsert, RoomUpsert, Uuid } from '@/api/types/models';
import { parseList, toBed, toBuilding, toFloor, toRoom, type Bed, type Building, type Floor, type Room } from './structureContract';

export type PropertyStructure = { buildings: Building[]; floors: Floor[]; rooms: Room[]; beds: Bed[] };

/** Keeps only records whose parent is in the set: what the server filter would have returned. */
export function scopeToProperty(propertyId: string, raw: PropertyStructure): PropertyStructure {
  const buildings = raw.buildings.filter((b) => b.propertyId === propertyId);
  const bIds = new Set(buildings.map((b) => b.id));
  const floors = raw.floors.filter((f) => bIds.has(f.buildingId));
  const fIds = new Set(floors.map((f) => f.id));
  const rooms = raw.rooms.filter((r) => fIds.has(r.floorId));
  const rIds = new Set(rooms.map((r) => r.id));
  const beds = raw.beds.filter((b) => rIds.has(b.roomId));
  return { buildings, floors, rooms, beds };
}

export async function fetchPropertyStructure(propertyId: Uuid): Promise<PropertyStructure> {
  const filter = { property_id: propertyId };
  const [buildings, floors, rooms, beds] = await Promise.all([
    buildingsService.list(filter),
    floorsService.list(filter),
    roomsService.list(filter),
    bedsService.list(filter),
  ]);
  return scopeToProperty(propertyId, {
    buildings: parseList(buildings, toBuilding),
    floors: parseList(floors, toFloor),
    rooms: parseList(rooms, toRoom),
    beds: parseList(beds, toBed),
  });
}

export type StructureKind = 'building' | 'floor' | 'room' | 'bed';

export type StructureSave =
  | { kind: 'building'; body: BuildingUpsert }
  | { kind: 'floor'; body: FloorUpsert }
  | { kind: 'room'; body: RoomUpsert }
  | { kind: 'bed'; body: BedUpsert };

/** Create (no id) or update (with id). The v0.1.0 body requires every required field even on update. */
export async function saveStructure(item: StructureSave): Promise<void> {
  if (item.kind === 'building') await buildingsService.save(item.body);
  else if (item.kind === 'floor') await floorsService.save(item.body);
  else if (item.kind === 'room') await roomsService.save(item.body);
  else await bedsService.save(item.body);
}

export async function removeStructure(kind: StructureKind, id: Uuid): Promise<void> {
  const service = { building: buildingsService, floor: floorsService, room: roomsService, bed: bedsService }[kind];
  await service.remove(id);
}
