import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import type { PropertyUpsert } from '@/api/types/models';
import { useSession } from '@/auth/session';
import { useUiPreview } from '@/dev/uiPreview';
import { fetchInventory } from '@/features/inventory/inventory';
import { useLocalPhotos, type PhotoSet } from './photos';
import { usePropertyContext } from '@/store/propertyContext';
import { propertyApi, type PropertySource } from './propertyApi';
import type { Property } from './propertyContract';
import { PREVIEW_TENANT_ID } from './previewPropertyStore';

/** Preview and real data never share a cache entry. */
export function usePropertySource(): PropertySource {
  return useUiPreview((s) => s.role) === 'owner' ? 'preview' : 'api';
}

export const propertyKeys = {
  all: (source: PropertySource) => ['properties', source] as const,
  list: (source: PropertySource) => ['properties', source, 'list'] as const,
  detail: (source: PropertySource, id: string) => ['properties', source, 'detail', id] as const,
};

/** Buildings / rooms / beds summary for the dashboard and property cards. Never blocks the screen if it fails. */
export function useInventoryQuery() {
  const source = usePropertySource();
  return useQuery({ queryKey: ['inventory', source] as const, queryFn: () => fetchInventory(source) });
}

export function usePropertiesQuery() {
  const source = usePropertySource();
  return useQuery({ queryKey: propertyKeys.list(source), queryFn: () => propertyApi.list(source) });
}

export function usePropertyQuery(id: string) {
  const source = usePropertySource();
  const qc = useQueryClient();
  return useQuery({
    queryKey: propertyKeys.detail(source, id),
    queryFn: () => propertyApi.get(id, source),
    // Show the row from the list instantly while the single record loads.
    placeholderData: () => qc.getQueryData<Property[]>(propertyKeys.list(source))?.find((p) => p.id === id),
  });
}

export function useSaveProperty() {
  const source = usePropertySource();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: PropertyUpsert) => propertyApi.save(body, source),
    onSuccess: () => qc.invalidateQueries({ queryKey: propertyKeys.all(source) }),
  });
}

export function useDeleteProperty() {
  const source = usePropertySource();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => propertyApi.remove(id, source),
    onSuccess: (_data, id) => {
      useLocalPhotos.setState((st) => {
        const rest = { ...st.byProperty };
        delete rest[id];
        return { byProperty: rest };
      });
      // A deleted property can't stay selected anywhere in the app.
      if (usePropertyContext.getState().scope === id) usePropertyContext.getState().setScope('all');
      qc.removeQueries({ queryKey: propertyKeys.detail(source, id) });
      void qc.invalidateQueries({ queryKey: ['inventory', source] });
      return qc.invalidateQueries({ queryKey: propertyKeys.list(source) });
    },
  });
}

/**
 * Keeps device photos and the visibility choice for a property on this phone (in memory) after a save.
 * For a new property the id isn't known from the (unverified) save response, so it is looked up by the
 * property code from a fresh list. Nothing here is sent to the server.
 */
export function useStoreLocalPhotos() {
  const source = usePropertySource();
  const qc = useQueryClient();
  const save = useLocalPhotos((s) => s.save);
  return async ({ existingId, code, set, hadServerPhoto }: { existingId?: string; code: string; set: PhotoSet; hadServerPhoto: boolean }): Promise<boolean> => {
    let id = existingId;
    if (!id) {
      try {
        const list = await qc.fetchQuery({ queryKey: propertyKeys.list(source), queryFn: () => propertyApi.list(source), staleTime: 0 });
        id = list.find((p) => p.code === code)?.id;
      } catch {
        return false;
      }
    }
    if (!id) return false;
    save(id, set, hadServerPhoto);
    return true;
  };
}

/**
 * The business id a new property must carry (PropertyUpsert.tenant_id is required).
 * Order: the session (if the login response carries it — unverified) → the single tenant all existing
 * properties share → none. Never guessed; when null the Add form explains why it can't save.
 */
export function useOwnerTenantId(properties: Property[] | undefined): string | null {
  const sessionTenant = useSession((s) => s.tenantId);
  const source = usePropertySource();
  if (source === 'preview') return PREVIEW_TENANT_ID;
  if (sessionTenant) return sessionTenant;
  const ids = new Set((properties ?? []).map((p) => p.tenantId).filter((v): v is string => !!v));
  return ids.size === 1 ? ([...ids][0] ?? null) : null;
}
