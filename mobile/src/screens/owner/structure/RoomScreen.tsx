import { StyleSheet, View } from 'react-native';
import { useNavigation, useRoute, type NavigationProp, type RouteProp } from '@react-navigation/native';
import { BedDouble, Info, Plus } from 'lucide-react-native';
import { useTranslation } from 'react-i18next';

import { AppHeader, AppText, Badge, BedStatusBadge, Button, Card, EmptyState, InfoRow, ListGroup, ListItem, Screen, SectionHeader } from '@/components';
import { usePropertyStructure } from '@/features/structure/queries';
import { bedCounts, canAddBed } from '@/features/structure/structureForms';
import { Gap, StructureBody, useCanManageStructure, useRecordMenu, useStructureRefresh } from '@/features/structure/StructureUi';
import type { OwnerStackParamList } from '@/navigation/types';
import { colors, spacing } from '@/theme';
import { formatINR } from '@/utils/format';
import { Missing } from './StructureListScreens';

type Nav = NavigationProp<OwnerStackParamList>;

/** Room → its beds: sharing capacity, per-bed rent and occupied / vacant status. */
export function RoomScreen() {
  const { t } = useTranslation();
  const navigation = useNavigation<Nav>();
  const { propertyId, roomId } = useRoute<RouteProp<OwnerStackParamList, 'StructureRoom'>>().params;
  const canManage = useCanManageStructure();
  const data = usePropertyStructure(propertyId).data;
  const room = data?.rooms.find((r) => r.id === roomId);
  const floor = data?.floors.find((f) => f.id === room?.floorId);
  const menu = useRecordMenu({
    propertyId,
    kind: 'room',
    id: roomId,
    name: room ? room.number : '',
    onEdit: () => room && navigation.navigate('StructureForm', { propertyId, kind: 'room', parentId: room.floorId, id: roomId }),
    onDeleted: () => navigation.goBack(),
  });
  const addBed = () => navigation.navigate('StructureForm', { propertyId, kind: 'bed', parentId: roomId });

  return (
    <Screen
      testID="room-screen"
      {...useStructureRefresh(propertyId)}
      header={
        <AppHeader
          title={room ? `${room.number} · ${t('structure.room.sharing', { count: room.capacity })}` : t('structure.beds.title')}
          subtitle={floor?.name}
          onBack={() => navigation.goBack()}
          right={room ? menu.button : undefined}
        />
      }
    >
      <StructureBody propertyId={propertyId}>
        {(s) => {
          const current = s.rooms.find((r) => r.id === roomId);
          if (!current) return <Missing />;
          const beds = s.beds.filter((b) => b.roomId === roomId).sort((a, b) => a.number.localeCompare(b.number, undefined, { numeric: true }));
          const c = bedCounts(beds);
          const full = !canAddBed(current, beds);
          return (
            <Gap>
              <Card>
                <InfoRow label={t('structure.room.type')} value={current.type} />
                <InfoRow label={t('structure.room.capacity')} value={t('structure.rooms.beds', { count: beds.length, capacity: current.capacity })} />
                <InfoRow label={t('structure.room.defaultRent')} value={t('structure.beds.perMonth', { amount: formatINR(current.monthlyRent) })} last />
              </Card>

              <View style={styles.counts} testID="room-counts">
                <Badge label={`${t('beds.occupied')} ${c.occupied}`} tone="success" dot />
                <Badge label={`${t('beds.available')} ${c.vacant}`} tone="info" dot />
                {c.other > 0 ? <Badge label={`+${c.other}`} tone="neutral" /> : null}
              </View>

              <SectionHeader title={t('structure.beds.title')} />
              {beds.length === 0 ? (
                <EmptyState icon={BedDouble} title={t('structure.beds.empty')} message={t('structure.beds.emptyMessage')} testID="beds-empty" />
              ) : (
                <ListGroup>
                  {beds.map((b, i) => (
                    <ListItem
                      key={b.id}
                      icon={BedDouble}
                      iconTone={b.status === 'occupied' ? 'success' : 'info'}
                      title={b.number}
                      subtitle={`${b.type} · ${t('structure.beds.perMonth', { amount: formatINR(b.monthlyRent) })}`}
                      right={<BedStatusBadge status={b.status} />}
                      showChevron={canManage}
                      last={i === beds.length - 1}
                      onPress={canManage ? () => navigation.navigate('StructureForm', { propertyId, kind: 'bed', parentId: roomId, id: b.id }) : undefined}
                      testID={`bed-row-${b.id}`}
                    />
                  ))}
                </ListGroup>
              )}

              {canManage && full ? (
                <View style={styles.note} testID="room-full">
                  <Info size={15} color={colors.ink2} />
                  <AppText variant="caption" color={colors.ink2} style={styles.flex}>
                    {t('structure.beds.full', { count: current.capacity })}
                  </AppText>
                </View>
              ) : null}
              {canManage && !full ? <Button label={t('structure.beds.add')} icon={Plus} variant="soft" onPress={addBed} testID="add-bed" /> : null}
            </Gap>
          );
        }}
      </StructureBody>
      {menu.overlays}
    </Screen>
  );
}

const styles = StyleSheet.create({
  counts: { flexDirection: 'row', gap: spacing.sm, flexWrap: 'wrap' },
  note: { flexDirection: 'row', gap: spacing.sm, alignItems: 'flex-start' },
  flex: { flex: 1 },
});
