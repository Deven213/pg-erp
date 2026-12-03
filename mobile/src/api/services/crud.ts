import { apiRequest } from '../client';
import type { Uuid } from '../types/models';

/**
 * Every resource in OpenAPI v0.1.0 follows the same pattern:
 *   GET    /resource          → list
 *   GET    /resource?id=uuid  → one record
 *   POST   /resource          → create (no id) or update (with id)
 *   DELETE /resource/{id}     → delete
 * Contract v0.2 (decision D9) adds optional parent filters to the structure lists
 * (buildings: property_id · floors: building_id, property_id · rooms: floor_id, building_id, property_id ·
 * beds: room_id, floor_id, building_id, property_id). A backend that predates v0.2 ignores them and returns
 * everything, so callers must still filter the result themselves (see features/structure/structureApi.ts).
 * No pagination or sorting parameters exist.
 */
export type CrudService<TUpsert, TRecord = unknown> = {
  list: (filters?: Record<string, Uuid>) => Promise<TRecord>;
  getById: (id: Uuid) => Promise<TRecord>;
  save: (body: TUpsert) => Promise<TRecord>;
  remove: (id: Uuid) => Promise<unknown>;
};

export function createCrudService<TUpsert, TRecord = unknown>(path: string): CrudService<TUpsert, TRecord> {
  return {
    list: (filters) => apiRequest<TRecord>({ method: 'GET', url: path, ...(filters ? { params: filters } : {}) }),
    getById: (id) => apiRequest<TRecord>({ method: 'GET', url: path, params: { id } }),
    save: (body) => apiRequest<TRecord>({ method: 'POST', url: path, data: body }),
    remove: (id) => apiRequest<unknown>({ method: 'DELETE', url: `${path}/${encodeURIComponent(id)}` }),
  };
}
