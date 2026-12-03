import { useState, type ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';
import { useNavigation, useRoute, type NavigationProp, type RouteProp } from '@react-navigation/native';
import { zodResolver } from '@hookform/resolvers/zod';
import { Controller, useForm, type Control, type FieldPath, type FieldValues } from 'react-hook-form';
import { AlertTriangle, Trash2 } from 'lucide-react-native';
import { useTranslation } from 'react-i18next';
import type { z } from 'zod';

import { ApiError } from '@/api/errors';
import { BED_STATUSES } from '@/api/types/models';
import { AppHeader, AppText, Button, ChipGroup, ConfirmDialog, ErrorState, FormSection, Screen, TextField, type TextFieldProps } from '@/components';
import { useDeleteStructure, usePropertyStructure, useSaveStructure } from '@/features/structure/queries';
import type { PropertyStructure, StructureSave } from '@/features/structure/structureApi';
import type { Bed, Building, Floor, Room } from '@/features/structure/structureContract';
import {
  bedDefaults,
  bedFormSchema,
  buildingDefaults,
  buildingFormSchema,
  canAddBed,
  capacityProblem,
  floorDefaults,
  floorFormSchema,
  roomDefaults,
  roomFormSchema,
  SHARING_PRESETS,
  toBedUpsert,
  toBuildingUpsert,
  toFloorUpsert,
  toRoomUpsert,
} from '@/features/structure/structureForms';
import { StructureBody, useCanManageStructure } from '@/features/structure/StructureUi';
import type { OwnerStackParamList } from '@/navigation/types';
import { useToast } from '@/providers/ToastProvider';
import { colors, spacing } from '@/theme';

type Params = OwnerStackParamList['StructureForm'];

/** Add or edit a building, floor, room or bed. */
export function StructureFormScreen() {
  const { t } = useTranslation();
  const navigation = useNavigation<NavigationProp<OwnerStackParamList>>();
  const params = useRoute<RouteProp<OwnerStackParamList, 'StructureForm'>>().params;
  const canManage = useCanManageStructure();
  const title = t(`structure.${params.kind}.${params.id ? 'editTitle' : 'addTitle'}`);
  const close = () => navigation.goBack();

  if (!canManage) {
    return (
      <Screen edges={['top', 'bottom']} header={<AppHeader title={title} onBack={close} backIcon="close" />}>
        <ErrorState error={new ApiError('forbidden', { status: 403 })} />
      </Screen>
    );
  }
  return <FormLoader params={params} title={title} onDone={close} />;
}

/** The form needs the current structure (existing record, siblings, capacity). Until it loads, show the frame. */
function FormLoader({ params, title, onDone }: { params: Params; title: string; onDone: () => void }) {
  const data = usePropertyStructure(params.propertyId).data;
  if (data) return <FormFor s={data} params={params} title={title} onDone={onDone} />;
  return (
    <Screen edges={['top', 'bottom']} header={<AppHeader title={title} onBack={onDone} backIcon="close" />}>
      <StructureBody propertyId={params.propertyId}>{() => null}</StructureBody>
    </Screen>
  );
}

function FormFor({ s, params, title, onDone }: { s: PropertyStructure; params: Params; title: string; onDone: () => void }) {
  const { kind, id, parentId } = params;
  if (kind === 'building') return <BuildingForm s={s} params={params} title={title} onDone={onDone} existing={s.buildings.find((b) => b.id === id)} />;
  if (kind === 'floor') return <FloorForm s={s} params={params} title={title} onDone={onDone} existing={s.floors.find((f) => f.id === id)} />;
  if (kind === 'room') return <RoomForm s={s} params={params} title={title} onDone={onDone} existing={s.rooms.find((r) => r.id === id)} />;
  const room = s.rooms.find((r) => r.id === parentId);
  return <BedForm s={s} params={params} title={title} onDone={onDone} existing={s.beds.find((b) => b.id === id)} room={room} />;
}

type FormProps<E> = { s: PropertyStructure; params: Params; title: string; onDone: () => void; existing?: E };

/** Shared save handling: toast + close on success, the server's message in a banner on failure. */
function useSubmit(propertyId: string, onDone: () => void) {
  const { t } = useTranslation();
  const toast = useToast();
  const save = useSaveStructure(propertyId);
  const submit = (item: StructureSave, name: string, isEdit: boolean) =>
    save.mutate(item, {
      onSuccess: () => {
        toast.show(t(isEdit ? 'structure.updated' : 'structure.created', { name }));
        onDone();
      },
    });
  const error = save.error ? ApiError.from(save.error).displayMessage(t) : null;
  return { submit, error, pending: save.isPending };
}

function Shell({ title, subtitle, onDone, onSave, pending, saveDisabled, error, children, extra }: { title: string; subtitle?: string; onDone: () => void; onSave: () => void; pending: boolean; saveDisabled?: boolean; error: string | null; children: ReactNode; extra?: ReactNode }) {
  const { t } = useTranslation();
  return (
    <Screen
      testID="structure-form-screen"
      edges={['top', 'bottom']}
      header={<AppHeader title={title} subtitle={subtitle} onBack={onDone} backIcon="close" />}
      footer={
        <>
          <Button label={t('common.cancel')} variant="secondary" onPress={onDone} style={styles.cancel} testID="form-cancel" />
          <Button label={t('structure.save')} onPress={onSave} loading={pending} disabled={saveDisabled} style={styles.flex} testID="structure-submit" />
        </>
      }
    >
      {error ? <Banner text={error} testID="save-error" /> : null}
      {children}
      {extra}
    </Screen>
  );
}

function Field<V extends FieldValues, O extends FieldValues>({ control, name, ...rest }: Omit<TextFieldProps, 'value' | 'onChangeText' | 'onBlur' | 'error'> & { control: Control<V, unknown, O>; name: FieldPath<V> }) {
  return (
    <Controller
      control={control}
      name={name}
      render={({ field, fieldState }) => (
        <TextField {...rest} ref={field.ref} testID={`field-${name}`} value={String(field.value ?? '')} onChangeText={field.onChange} onBlur={field.onBlur} error={fieldState.error?.message} />
      )}
    />
  );
}

// ---------------- building ----------------

function BuildingForm({ params, title, onDone, existing }: FormProps<Building>) {
  const { t } = useTranslation();
  const { control, handleSubmit } = useForm<z.input<typeof buildingFormSchema>, unknown, z.output<typeof buildingFormSchema>>({
    resolver: zodResolver(buildingFormSchema),
    defaultValues: buildingDefaults(existing),
  });
  const { submit, error, pending } = useSubmit(params.propertyId, onDone);
  const onSave = handleSubmit((v) => submit({ kind: 'building', body: toBuildingUpsert(v, params.parentId, existing) }, v.name, !!existing));
  if (params.id && !existing) return <Gone title={title} onDone={onDone} />;
  return (
    <Shell title={title} subtitle={existing?.name} onDone={onDone} onSave={() => void onSave()} pending={pending} error={error}>
      <FormSection title={t('structure.details')}>
        <Field control={control} name="name" label={t('structure.building.name')} required maxLength={100} placeholder={t('structure.building.namePlaceholder')} />
        <Field control={control} name="code" label={t('structure.building.code')} required maxLength={50} placeholder={t('structure.building.codePlaceholder')} autoCapitalize="characters" />
        <Field control={control} name="totalFloors" label={t('structure.building.totalFloors')} required keyboardType="number-pad" maxLength={3} helperText={t('structure.building.totalFloorsHelp')} />
        <Field control={control} name="description" label={t('structure.building.description')} multiline />
      </FormSection>
    </Shell>
  );
}

// ---------------- floor ----------------

function FloorForm({ s, params, title, onDone, existing }: FormProps<Floor>) {
  const { t } = useTranslation();
  const siblings = s.floors.filter((f) => f.buildingId === (existing?.buildingId ?? params.parentId));
  const { control, handleSubmit } = useForm<z.input<typeof floorFormSchema>, unknown, z.output<typeof floorFormSchema>>({
    resolver: zodResolver(floorFormSchema),
    defaultValues: floorDefaults(existing, siblings),
  });
  const { submit, error, pending } = useSubmit(params.propertyId, onDone);
  const onSave = handleSubmit((v) => submit({ kind: 'floor', body: toFloorUpsert(v, params.parentId, existing) }, v.name, !!existing));
  if (params.id && !existing) return <Gone title={title} onDone={onDone} />;
  const building = s.buildings.find((b) => b.id === (existing?.buildingId ?? params.parentId));
  return (
    <Shell title={title} subtitle={building?.name} onDone={onDone} onSave={() => void onSave()} pending={pending} error={error}>
      <FormSection title={t('structure.details')}>
        <Field control={control} name="number" label={t('structure.floor.number')} required keyboardType="numbers-and-punctuation" maxLength={4} helperText={t('structure.floor.numberHelp')} />
        <Field control={control} name="name" label={t('structure.floor.name')} required maxLength={50} />
        <Field control={control} name="totalRooms" label={t('structure.floor.totalRooms')} required keyboardType="number-pad" maxLength={3} helperText={t('structure.floor.totalRoomsHelp')} />
      </FormSection>
    </Shell>
  );
}

// ---------------- room ----------------

function RoomForm({ s, params, title, onDone, existing }: FormProps<Room>) {
  const { t } = useTranslation();
  const beds = existing ? s.beds.filter((b) => b.roomId === existing.id) : [];
  const frozen = beds.some((b) => b.status === 'occupied');
  const { control, handleSubmit, setError, setValue } = useForm<z.input<typeof roomFormSchema>, unknown, z.output<typeof roomFormSchema>>({
    resolver: zodResolver(roomFormSchema),
    defaultValues: roomDefaults(existing),
  });
  const { submit, error, pending } = useSubmit(params.propertyId, onDone);
  const onSave = handleSubmit((v) => {
    // Same rule as the backend (D2), checked first so the owner sees which field to fix.
    const problem = capacityProblem(existing, beds, v.capacity);
    if (problem) {
      setError('capacity', { message: problem === 'occupied' ? t('structure.room.capacityFrozen') : t('structure.room.capacityBelowBeds', { count: beds.length }) });
      return;
    }
    submit({ kind: 'room', body: toRoomUpsert(v, params.parentId, existing) }, v.number, !!existing);
  });
  if (params.id && !existing) return <Gone title={title} onDone={onDone} />;
  const floor = s.floors.find((f) => f.id === (existing?.floorId ?? params.parentId));
  return (
    <Shell title={title} subtitle={existing ? existing.number : floor?.name} onDone={onDone} onSave={() => void onSave()} pending={pending} error={error}>
      <FormSection title={t('structure.details')}>
        <Field control={control} name="number" label={t('structure.room.number')} required maxLength={30} placeholder={t('structure.room.numberPlaceholder')} />
        <Field control={control} name="type" label={t('structure.room.type')} required maxLength={50} placeholder={t('structure.room.typePlaceholder')} />
      </FormSection>
      <FormSection title={t('structure.room.capacity')} description={frozen ? t('structure.room.capacityFrozen') : t('structure.room.capacityHelp')}>
        <Controller
          control={control}
          name="capacity"
          render={({ field }) =>
            frozen ? (
              <View />
            ) : (
              <ChipGroup
                scroll
                accessibilityLabel={t('structure.room.capacity')}
                options={SHARING_PRESETS.map((n) => ({ value: n, label: t('structure.room.sharing', { count: Number(n) }) }))}
                value={(SHARING_PRESETS as readonly string[]).includes(String(field.value)) ? String(field.value) : ''}
                onChange={(v) => setValue('capacity', v, { shouldValidate: true })}
              />
            )
          }
        />
        <Field control={control} name="capacity" label={t('structure.room.capacity')} required keyboardType="number-pad" maxLength={2} readOnly={frozen} />
      </FormSection>
      <FormSection title={t('structure.room.rent')}>
        <Field control={control} name="rent" label={t('structure.room.rent')} required keyboardType="decimal-pad" prefix="₹" maxLength={12} helperText={t('structure.room.rentHelp')} />
        <Field control={control} name="description" label={t('structure.room.description')} multiline />
      </FormSection>
    </Shell>
  );
}

// ---------------- bed ----------------

function BedForm({ s, params, title, onDone, existing, room }: FormProps<Bed> & { room?: Room }) {
  const { t } = useTranslation();
  const toast = useToast();
  const remove = useDeleteStructure(params.propertyId);
  const [confirming, setConfirming] = useState(false);
  const siblings = room ? s.beds.filter((b) => b.roomId === room.id && b.id !== existing?.id) : [];
  const { control, handleSubmit, setValue } = useForm<z.input<typeof bedFormSchema>, unknown, z.output<typeof bedFormSchema>>({
    resolver: zodResolver(bedFormSchema),
    defaultValues: room ? bedDefaults(existing, room, siblings) : undefined,
  });
  const { submit, error, pending } = useSubmit(params.propertyId, onDone);
  if (!room || (params.id && !existing)) return <Gone title={title} onDone={onDone} />;
  // Mirrors the backend (D2): a full room can't take another bed.
  const full = !existing && !canAddBed(room, siblings);
  const onSave = handleSubmit((v) => submit({ kind: 'bed', body: toBedUpsert(v, room.id, existing) }, v.number, !!existing));
  const occupied = existing?.status === 'occupied';

  const deleteBed = () =>
    existing &&
    remove.mutate(
      { kind: 'bed', id: existing.id },
      {
        onSuccess: () => {
          setConfirming(false);
          toast.show(t('structure.deleted', { name: existing.number }));
          onDone();
        },
        onError: (e) => {
          setConfirming(false);
          toast.show(ApiError.from(e).displayMessage(t), 'error');
        },
      },
    );

  return (
    <Shell
      title={title}
      subtitle={`${room.number} · ${t('structure.room.sharing', { count: room.capacity })}`}
      onDone={onDone}
      onSave={() => void onSave()}
      pending={pending}
      saveDisabled={full}
      error={full ? t('structure.beds.full', { count: room.capacity }) : error}
      extra={
        existing ? (
          <View style={styles.deleteBox}>
            <Button label={t('structure.delete')} icon={Trash2} variant="dangerSoft" disabled={occupied} onPress={() => setConfirming(true)} testID="bed-delete" />
            {occupied ? (
              <AppText variant="caption" color={colors.ink2}>
                {t('structure.bed.occupiedLocked')}
              </AppText>
            ) : null}
            <ConfirmDialog
              visible={confirming}
              destructive
              icon={Trash2}
              title={t('structure.deleteTitle', { name: existing.number })}
              message={t('structure.deleteMessage')}
              confirmLabel={t('structure.delete')}
              loading={remove.isPending}
              onConfirm={() => void deleteBed()}
              onCancel={() => setConfirming(false)}
            />
          </View>
        ) : undefined
      }
    >
      <FormSection title={t('structure.details')}>
        <Field control={control} name="number" label={t('structure.bed.number')} required maxLength={30} />
        <Field control={control} name="type" label={t('structure.bed.type')} required maxLength={50} placeholder={t('structure.bed.typePlaceholder')} />
        <Field control={control} name="rent" label={t('structure.bed.rent')} required keyboardType="decimal-pad" prefix="₹" maxLength={12} helperText={t('structure.bed.rentHelp')} />
      </FormSection>
      <FormSection title={t('structure.bed.status')} description={t('structure.bed.statusHelp')}>
        <Controller
          control={control}
          name="status"
          render={({ field }) => (
            <ChipGroup
              accessibilityLabel={t('structure.bed.status')}
              options={BED_STATUSES.map((st) => ({ value: st, label: t(`beds.${st}`) }))}
              value={field.value}
              onChange={(v) => setValue('status', v, { shouldValidate: true })}
            />
          )}
        />
      </FormSection>
    </Shell>
  );
}

function Gone({ title, onDone }: { title: string; onDone: () => void }) {
  const { t } = useTranslation();
  return (
    <Screen edges={['top', 'bottom']} header={<AppHeader title={title} onBack={onDone} backIcon="close" />}>
      <ErrorState error={new ApiError('notFound', { serverMessage: t('structure.notFound') })} />
    </Screen>
  );
}

function Banner({ text, testID }: { text: string; testID?: string }) {
  return (
    <View style={styles.banner} testID={testID}>
      <AlertTriangle size={16} color={colors.red} />
      <AppText variant="bodySmall" color={colors.red} style={styles.flex}>
        {text}
      </AppText>
    </View>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  cancel: { flex: 0.6 },
  deleteBox: { gap: spacing.sm },
  banner: { flexDirection: 'row', gap: spacing.sm, alignItems: 'flex-start', backgroundColor: colors.red50, borderRadius: 12, padding: spacing.md },
});
