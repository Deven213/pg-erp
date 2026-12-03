import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { usePropertySource } from '@/features/properties/queries';
import { fetchPropertyStructure, removeStructure, saveStructure, type StructureKind, type StructureSave } from './structureApi';

export const structureKeys = {
  all: ['structure'] as const,
  property: (propertyId: string) => ['structure', propertyId] as const,
};

/**
 * The whole structure of one property. Every structure screen reads from this one query.
 * Never runs in the UI preview: preview properties exist only on the phone.
 */
export function usePropertyStructure(propertyId: string) {
  const live = usePropertySource() === 'api';
  return useQuery({ queryKey: structureKeys.property(propertyId), queryFn: () => fetchPropertyStructure(propertyId), enabled: live && propertyId.length > 0 });
}

/** After any change: refresh this property's structure and the dashboard/property occupancy counts. */
function useInvalidate(propertyId: string) {
  const qc = useQueryClient();
  return () =>
    Promise.all([qc.invalidateQueries({ queryKey: structureKeys.property(propertyId) }), qc.invalidateQueries({ queryKey: ['inventory'] })]);
}

export function useSaveStructure(propertyId: string) {
  const invalidate = useInvalidate(propertyId);
  return useMutation({ mutationFn: (item: StructureSave) => saveStructure(item), onSuccess: invalidate });
}

export function useDeleteStructure(propertyId: string) {
  const invalidate = useInvalidate(propertyId);
  return useMutation({ mutationFn: ({ kind, id }: { kind: StructureKind; id: string }) => removeStructure(kind, id), onSuccess: invalidate });
}
