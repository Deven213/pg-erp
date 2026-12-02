import { useNavigation, type NavigationProp } from '@react-navigation/native';

import { useCan } from '@/auth/capabilities';
import { PropertySwitcher } from '@/components/property/PropertySwitcher';
import type { OwnerStackParamList } from '@/navigation/types';
import { propertySubtitle, usePropertyScope } from './usePropertyScope';

/** The switcher wired to the real property list and the shared property context. Used in Owner screen headers. */
export function OwnerPropertySwitcher() {
  const navigation = useNavigation<NavigationProp<OwnerStackParamList>>();
  const { properties, scope, setScope } = usePropertyScope();
  const canManage = useCan('properties.manage');
  return (
    <PropertySwitcher
      properties={properties.map((p) => ({ id: p.id, name: p.name, subtitle: propertySubtitle(p) || undefined }))}
      scope={scope}
      onChange={setScope}
      onAddProperty={canManage ? () => navigation.navigate('PropertyForm', {}) : undefined}
    />
  );
}
