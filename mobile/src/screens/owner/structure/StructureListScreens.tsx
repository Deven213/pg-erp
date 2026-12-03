import { useNavigation, useRoute, type NavigationProp, type RouteProp } from '@react-navigation/native';
import { Building2, DoorOpen, Layers, Plus, SearchX } from 'lucide-react-native';
import { useTranslation } from 'react-i18next';

import { AppHeader, Button, EmptyState, ListGroup, ListItem, Screen } from '@/components';
import { usePropertyQuery } from '@/features/properties/queries';
import { usePropertyStructure } from '@/features/structure/queries';
import type { PropertyStructure } from '@/features/structure/structureApi';
import { bedCounts } from '@/features/structure/structureForms';
import { Gap, OccupancyLine, StructureBody, useCanManageStructure, useRecordMenu, useStructureRefresh } from '@/features/structure/StructureUi';
import type { OwnerStackParamList } from '@/navigation/types';

type Nav = NavigationProp<OwnerStackParamList>;

function countsFor(s: PropertyStructure, floorIds: string[]) {
  const f = new Set(floorIds);
  const roomIds = new Set(s.rooms.filter((r) => f.has(r.floorId)).map((r) => r.id));
  return bedCounts(s.beds.filter((b) => roomIds.has(b.roomId)));
}

export function Missing() {
  const { t } = useTranslation();
  return <EmptyState icon={SearchX} title={t('structure.notFound')} testID="structure-missing" />;
}

/** Property → Buildings. */
export function BuildingsScreen() {
  const { t } = useTranslation();
  const navigation = useNavigation<Nav>();
  const { propertyId } = useRoute<RouteProp<OwnerStackParamList, 'StructureBuildings'>>().params;
  const property = usePropertyQuery(propertyId);
  const canManage = useCanManageStructure();
  const add = () => navigation.navigate('StructureForm', { propertyId, kind: 'building', parentId: propertyId });

  return (
    <Screen
      testID="buildings-screen"
      {...useStructureRefresh(propertyId)}
      header={
        <AppHeader
          title={t('structure.buildings.title')}
          subtitle={property.data?.name}
          onBack={() => navigation.goBack()}
          right={canManage ? <Button label={t('structure.create')} icon={Plus} size="sm" fullWidth={false} onPress={add} testID="add-building" /> : undefined}
        />
      }
    >
      <StructureBody propertyId={propertyId}>
        {(s) =>
          s.buildings.length === 0 ? (
            <EmptyState
              icon={Building2}
              title={t('structure.buildings.empty')}
              message={t('structure.buildings.emptyMessage')}
              actionLabel={canManage ? t('structure.buildings.add') : undefined}
              onAction={canManage ? add : undefined}
              testID="buildings-empty"
            />
          ) : (
            <Gap>
              <OccupancyLine beds={s.beds} testID="property-occupancy" />
              <ListGroup>
                {s.buildings.map((b, i) => {
                  const floors = s.floors.filter((f) => f.buildingId === b.id);
                  const c = countsFor(
                    s,
                    floors.map((f) => f.id),
                  );
                  return (
                    <ListItem
                      key={b.id}
                      icon={Building2}
                      iconTone="info"
                      title={b.name}
                      subtitle={`${b.code} · ${t('structure.buildings.floors', { count: floors.length, total: b.totalFloors })}`}
                      meta={t('structure.summary', { occupied: c.occupied, vacant: c.vacant, total: c.total })}
                      showChevron
                      last={i === s.buildings.length - 1}
                      onPress={() => navigation.navigate('StructureBuilding', { propertyId, buildingId: b.id })}
                      testID={`building-row-${b.id}`}
                    />
                  );
                })}
              </ListGroup>
            </Gap>
          )
        }
      </StructureBody>
    </Screen>
  );
}

/** Building → Floors. Edit or delete the building from the ⋯ menu. */
export function BuildingScreen() {
  const { t } = useTranslation();
  const navigation = useNavigation<Nav>();
  const { propertyId, buildingId } = useRoute<RouteProp<OwnerStackParamList, 'StructureBuilding'>>().params;
  const canManage = useCanManageStructure();
  const data = usePropertyStructure(propertyId).data;
  const building = data?.buildings.find((b) => b.id === buildingId);
  const floorCount = data?.floors.filter((f) => f.buildingId === buildingId).length ?? 0;
  const menu = useRecordMenu({
    propertyId,
    kind: 'building',
    id: buildingId,
    name: building?.name ?? '',
    onEdit: () => navigation.navigate('StructureForm', { propertyId, kind: 'building', parentId: propertyId, id: buildingId }),
    onDeleted: () => navigation.goBack(),
  });
  const add = () => navigation.navigate('StructureForm', { propertyId, kind: 'floor', parentId: buildingId });

  return (
    <Screen
      testID="building-screen"
      {...useStructureRefresh(propertyId)}
      header={
        <AppHeader
          title={building?.name ?? t('structure.floors.title')}
          subtitle={building ? t('structure.buildings.floors', { count: floorCount, total: building.totalFloors }) : undefined}
          onBack={() => navigation.goBack()}
          right={building ? menu.button : undefined}
        />
      }
    >
      <StructureBody propertyId={propertyId}>
        {(s) => {
          if (!s.buildings.some((b) => b.id === buildingId)) return <Missing />;
          const floors = s.floors.filter((f) => f.buildingId === buildingId).sort((a, b) => a.number - b.number);
          if (floors.length === 0)
            return (
              <EmptyState
                icon={Layers}
                title={t('structure.floors.empty')}
                message={t('structure.floors.emptyMessage')}
                actionLabel={canManage ? t('structure.floors.add') : undefined}
                onAction={canManage ? add : undefined}
                testID="floors-empty"
              />
            );
          return (
            <Gap>
              <ListGroup>
                {floors.map((f, i) => {
                  const roomCount = s.rooms.filter((r) => r.floorId === f.id).length;
                  const c = countsFor(s, [f.id]);
                  return (
                    <ListItem
                      key={f.id}
                      icon={Layers}
                      iconTone="info"
                      title={f.name}
                      subtitle={t('structure.floors.rooms', { count: roomCount, total: f.totalRooms })}
                      meta={t('structure.summary', { occupied: c.occupied, vacant: c.vacant, total: c.total })}
                      showChevron
                      last={i === floors.length - 1}
                      onPress={() => navigation.navigate('StructureFloor', { propertyId, floorId: f.id })}
                      testID={`floor-row-${f.id}`}
                    />
                  );
                })}
              </ListGroup>
              {canManage ? <Button label={t('structure.floors.add')} icon={Plus} variant="soft" onPress={add} testID="add-floor" /> : null}
            </Gap>
          );
        }}
      </StructureBody>
      {menu.overlays}
    </Screen>
  );
}

/** Floor → Rooms. Edit or delete the floor from the ⋯ menu. */
export function FloorScreen() {
  const { t } = useTranslation();
  const navigation = useNavigation<Nav>();
  const { propertyId, floorId } = useRoute<RouteProp<OwnerStackParamList, 'StructureFloor'>>().params;
  const canManage = useCanManageStructure();
  const data = usePropertyStructure(propertyId).data;
  const floor = data?.floors.find((f) => f.id === floorId);
  const building = data?.buildings.find((b) => b.id === floor?.buildingId);
  const menu = useRecordMenu({
    propertyId,
    kind: 'floor',
    id: floorId,
    name: floor?.name ?? '',
    onEdit: () => floor && navigation.navigate('StructureForm', { propertyId, kind: 'floor', parentId: floor.buildingId, id: floorId }),
    onDeleted: () => navigation.goBack(),
  });
  const add = () => navigation.navigate('StructureForm', { propertyId, kind: 'room', parentId: floorId });

  return (
    <Screen
      testID="floor-screen"
      {...useStructureRefresh(propertyId)}
      header={<AppHeader title={floor?.name ?? t('structure.rooms.title')} subtitle={building?.name} onBack={() => navigation.goBack()} right={floor ? menu.button : undefined} />}
    >
      <StructureBody propertyId={propertyId}>
        {(s) => {
          const current = s.floors.find((f) => f.id === floorId);
          if (!current) return <Missing />;
          const rooms = s.rooms.filter((r) => r.floorId === floorId).sort((a, b) => a.number.localeCompare(b.number, undefined, { numeric: true }));
          if (rooms.length === 0)
            return (
              <EmptyState
                icon={DoorOpen}
                title={t('structure.rooms.empty')}
                message={t('structure.rooms.emptyMessage')}
                actionLabel={canManage ? t('structure.rooms.add') : undefined}
                onAction={canManage ? add : undefined}
                testID="rooms-empty"
              />
            );
          return (
            <Gap>
              <OccupancyLine beds={s.beds.filter((b) => rooms.some((r) => r.id === b.roomId))} />
              <ListGroup>
                {rooms.map((r, i) => {
                  const beds = s.beds.filter((b) => b.roomId === r.id);
                  const c = bedCounts(beds);
                  return (
                    <ListItem
                      key={r.id}
                      icon={DoorOpen}
                      iconTone="info"
                      title={`${r.number} · ${t('structure.room.sharing', { count: r.capacity })}`}
                      subtitle={`${r.type} · ${t('structure.rooms.beds', { count: beds.length, capacity: r.capacity })}`}
                      meta={t('structure.summary', { occupied: c.occupied, vacant: c.vacant, total: c.total })}
                      showChevron
                      last={i === rooms.length - 1}
                      onPress={() => navigation.navigate('StructureRoom', { propertyId, roomId: r.id })}
                      testID={`room-row-${r.id}`}
                    />
                  );
                })}
              </ListGroup>
              {canManage ? <Button label={t('structure.rooms.add')} icon={Plus} variant="soft" onPress={add} testID="add-room" /> : null}
            </Gap>
          );
        }}
      </StructureBody>
      {menu.overlays}
    </Screen>
  );
}
