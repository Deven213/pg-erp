import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Image, Pressable, StyleSheet, View } from 'react-native';
import { useNavigation, useRoute, type RouteProp } from '@react-navigation/native';
import { Controller, useForm, useWatch, type Control, type FieldPath } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { CircleAlert, Info } from 'lucide-react-native';
import { useTranslation } from 'react-i18next';

import { ApiError } from '@/api/errors';
import { AppHeader, AppText, Badge, Button, Card, ConfirmDialog, ErrorState, FormSection, InfoRow, LoadingState, Screen, TextField, type TextFieldProps } from '@/components';
import { SelectField } from '@/components/common/SelectField';
import { useCan } from '@/auth/capabilities';
import { occupancyRate } from '@/features/inventory/inventory';
import { FormSteps } from '@/features/properties/FormSteps';
import { stateOptions } from '@/features/properties/indianStates';
import { PhotoManager } from '@/features/properties/PhotoManager';
import { emptyPhotoSet, orderedForDisplay, PHOTO_UPLOAD_AVAILABLE, photoSetFor, photoSetsEqual, useLocalPhotos, type PhotoSet } from '@/features/properties/photos';
import type { Property } from '@/features/properties/propertyContract';
import {
  emptyPropertyForm,
  formValuesFrom,
  otherTypeError,
  propertyFormSchema,
  toPropertyUpsert,
  type PropertyFormOutput,
  type PropertyFormValues,
} from '@/features/properties/propertyForm';
import { OTHER_TYPE, PROPERTY_TYPE_CHOICES, PROPERTY_TYPE_MAX, resolvePropertyType, type PropertyTypeChoice } from '@/features/properties/propertyType';
import { useInventoryQuery, useOwnerTenantId, usePropertiesQuery, usePropertyQuery, useSaveProperty, useStoreLocalPhotos } from '@/features/properties/queries';
import type { OwnerStackParamList } from '@/navigation/types';
import { useToast } from '@/providers/ToastProvider';
import { colors, radius, spacing, tones } from '@/theme';

/** Add property (no propertyId) or Edit property (with propertyId). */
export function PropertyFormScreen() {
  const { t } = useTranslation();
  const navigation = useNavigation();
  const { propertyId, step } = useRoute<RouteProp<OwnerStackParamList, 'PropertyForm'>>().params ?? {};
  const title = propertyId ? t('properties.editTitle') : t('properties.addTitle');
  const initialStep = step === 'photos' ? PHOTOS_STEP : 0;
  const canManage = useCan('properties.manage');
  // Defence in depth: the backend refuses writes for roles without access; the form isn't offered either.
  if (!canManage) {
    return (
      <Screen edges={['top', 'bottom']} header={<AppHeader title={title} onBack={() => navigation.goBack()} backIcon="close" />}>
        <ErrorState error={new ApiError('forbidden', { status: 403 })} />
      </Screen>
    );
  }
  if (!propertyId) return <PropertyForm title={title} initialStep={initialStep} onDone={() => navigation.goBack()} />;
  return <EditLoader propertyId={propertyId} title={title} initialStep={initialStep} onDone={() => navigation.goBack()} />;
}

function EditLoader({ propertyId, title, initialStep, onDone }: { propertyId: string; title: string; initialStep: number; onDone: () => void }) {
  const navigation = useNavigation();
  const query = usePropertyQuery(propertyId);
  const header = <AppHeader title={title} onBack={() => navigation.goBack()} backIcon="close" />;
  // Edit only from the server's copy, not the list placeholder, so no field is overwritten with stale data.
  if (query.isPending || query.isPlaceholderData) {
    return (
      <Screen edges={['top', 'bottom']} header={header}>
        <LoadingState rows={6} />
      </Screen>
    );
  }
  if (query.isError) {
    return (
      <Screen edges={['top', 'bottom']} header={header}>
        <ErrorState error={query.error} onRetry={() => void query.refetch()} retrying={query.isRefetching} />
      </Screen>
    );
  }
  return <PropertyForm title={title} existing={query.data} initialStep={initialStep} onDone={onDone} />;
}

type FieldName = keyof PropertyFormValues;
type StepDef = { key: 'basics' | 'location' | 'photos' | 'review'; fields: FieldName[] };

/** Only fields the API stores (PropertyUpsert). Requested fields with no backend support are left out on purpose. */
const STEPS: StepDef[] = [
  { key: 'basics', fields: ['name', 'code', 'typeChoice', 'typeOther', 'description'] },
  { key: 'location', fields: ['address', 'city', 'state', 'pincode'] },
  { key: 'photos', fields: [] },
  { key: 'review', fields: [] },
];
const PHOTOS_STEP = 2;
const REVIEW_STEP = STEPS.length - 1;
/** Keyboard "Next" order across text inputs. */
const ORDER: FieldName[] = ['name', 'code', 'typeOther', 'description', 'address', 'city', 'pincode'];

function PropertyForm({ title, existing, initialStep, onDone }: { title: string; existing?: Property; initialStep: number; onDone: () => void }) {
  const { t } = useTranslation();
  const toast = useToast();
  const navigation = useNavigation();
  const list = usePropertiesQuery();
  const tenantId = useOwnerTenantId(list.data);
  const save = useSaveProperty();
  const storeLocalPhotos = useStoreLocalPhotos();
  const [discardAction, setDiscardAction] = useState<null | (() => void)>(null);
  const saved = useRef(false);
  const [step, setStep] = useState(initialStep);
  // When editing, every step already holds valid saved data, so all steps can be opened directly.
  const [reached, setReached] = useState(existing ? REVIEW_STEP : initialStep);
  const [stepError, setStepError] = useState(false);

  const localRecord = useLocalPhotos((st) => (existing ? st.byProperty[existing.id] : undefined));
  // Photos are edited here and only kept on save. Initial set is fixed for this visit of the screen.
  const [initialPhotos] = useState<PhotoSet>(() => (existing ? photoSetFor(existing.imageUrl, localRecord) : emptyPhotoSet()));
  const [photos, setPhotos] = useState<PhotoSet>(initialPhotos);
  const hadServerPhoto = initialPhotos.photos.some((p) => p.source === 'server');

  const { control, handleSubmit, formState, setFocus, setError, getValues, getFieldState, trigger } = useForm<PropertyFormValues, unknown, PropertyFormOutput>({
    resolver: zodResolver(propertyFormSchema),
    defaultValues: existing ? formValuesFrom(existing) : emptyPropertyForm,
    mode: 'onTouched',
  });
  const values = useWatch({ control }) as PropertyFormValues;
  const typeChoice = values.typeChoice;
  const dirty = formState.isDirty || !photoSetsEqual(photos, initialPhotos);

  // Ask before throwing away typed changes (back button, swipe, hardware back).
  useEffect(
    () =>
      navigation.addListener('beforeRemove', (e) => {
        if (!dirty || saved.current) return;
        e.preventDefault();
        setDiscardAction(() => () => navigation.dispatch(e.data.action));
      }),
    [navigation, dirty],
  );

  const blockedByTenant = !existing && !tenantId && !list.isPending;
  const stepNames = STEPS.map((s) => t(`propertyForm.steps.${s.key}`));

  /** Validates one step's fields (plus the "Other" rule) and focuses the first problem. */
  const validateStep = async (i: number): Promise<boolean> => {
    const fields = STEPS[i]!.fields;
    if (fields.length === 0) return true;
    const ok = await trigger(fields as FieldPath<PropertyFormValues>[]);
    const otherMsg = fields.includes('typeOther') ? otherTypeError(getValues()) : null;
    if (otherMsg) setError('typeOther', { message: otherMsg });
    if (!ok || otherMsg) {
      const first = ORDER.find((f) => fields.includes(f) && (getFieldState(f).error || (f === 'typeOther' && otherMsg)));
      if (first) setFocus(first);
      return false;
    }
    return true;
  };

  const goTo = (i: number) => {
    setStepError(false);
    setStep(i);
    setReached((r) => Math.max(r, i));
  };

  const next = async () => {
    if (await validateStep(step)) goTo(step + 1);
    else setStepError(true);
  };

  /** Step bar / review "Edit" links: going back is always allowed; going forward checks the current step first. */
  const jump = async (i: number) => {
    if (i < step) return goTo(i);
    for (let s = step; s < i; s += 1) {
      if (!(await validateStep(s))) {
        goTo(s);
        setStepError(true);
        return;
      }
    }
    goTo(i);
  };

  const back = () => (step > 0 ? goTo(step - 1) : navigation.goBack());

  const onValid = (v: PropertyFormOutput) => {
    if (save.isPending) return;
    const tenant = existing?.tenantId ?? tenantId;
    if (!tenant) return;
    const removeServerPhoto = hadServerPhoto && !photos.photos.some((p) => p.source === 'server');
    save.mutate(toPropertyUpsert(v, { tenantId: tenant, existing, removeServerPhoto }), {
      onSuccess: () => {
        saved.current = true;
        // Device photos and visibility stay on this phone only (no upload endpoint). Kept per property id.
        if (existing || photos.photos.length > 0 || photos.visibility !== 'private') {
          void storeLocalPhotos({ existingId: existing?.id, code: v.code, set: photos, hadServerPhoto });
        }
        toast.show(existing ? t('properties.updated', { name: v.name }) : t('properties.created', { name: v.name }));
        onDone();
      },
    });
  };
  // Final save re-checks everything and opens the first step that still has a problem.
  const submit = () =>
    handleSubmit(onValid, (errors) => {
      const idx = STEPS.findIndex((s) => s.fields.some((f) => errors[f]));
      if (idx >= 0) {
        goTo(idx);
        setStepError(true);
      }
    })();

  const saveError = save.error ? ApiError.from(save.error) : null;
  const nextField = (name: FieldName): FieldName => {
    const n = ORDER[ORDER.indexOf(name) + 1] ?? name;
    return n === 'typeOther' && typeChoice !== OTHER_TYPE ? nextField(n) : n;
  };
  const fieldProps = (name: FieldName) => ({ control, name, onNext: () => setFocus(nextField(name)) });
  const isReview = step === REVIEW_STEP;

  return (
    <Screen
      testID="property-form-screen"
      edges={['top', 'bottom']}
      scrollKey={step}
      header={<AppHeader title={title} subtitle={existing?.name} onBack={() => navigation.goBack()} backIcon="close" />}
      footer={
        <>
          <Button label={step === 0 ? t('common.cancel') : t('propertyForm.back')} variant="secondary" onPress={back} style={styles.cancel} testID="form-back" />
          {isReview ? (
            <Button
              label={existing ? t('properties.saveChanges') : t('propertyForm.create')}
              onPress={() => void submit()}
              loading={save.isPending}
              disabled={blockedByTenant || (!existing && list.isPending)}
              style={styles.flex}
              testID="property-submit"
            />
          ) : (
            <Button label={step === REVIEW_STEP - 1 ? t('propertyForm.review') : t('propertyForm.continue')} onPress={() => void next()} style={styles.flex} testID="form-next" />
          )}
        </>
      }
    >
      <FormSteps steps={stepNames} current={step} reachable={reached} onSelect={(i) => void jump(i)} />

      {blockedByTenant ? <Banner tone="warning" text={t('properties.noTenant')} testID="no-tenant-banner" /> : null}
      {saveError && isReview ? <Banner tone="danger" text={saveError.displayMessage(t)} testID="save-error" /> : null}
      {stepError ? <Banner tone="danger" text={t('validation.fixFields')} testID="step-error" /> : null}

      {step === 0 ? (
        <FormSection title={t('propertyForm.steps.basics')} description={t('propertyForm.basicsHint')}>
          <Field {...fieldProps('name')} label={t('properties.fields.name')} required maxLength={200} placeholder={t('properties.placeholders.name')} autoCapitalize="words" />
          <Controller
            control={control}
            name="typeChoice"
            render={({ field, fieldState }) => (
              <SelectField<PropertyTypeChoice>
                label={t('properties.fields.type')}
                required
                value={field.value as PropertyTypeChoice | ''}
                options={PROPERTY_TYPE_CHOICES.map((v) => ({ value: v, label: v === OTHER_TYPE ? t('properties.typeOther') : v, description: t(`properties.typeHints.${TYPE_HINT[v]}`) }))}
                onChange={(v) => {
                  field.onChange(v);
                  field.onBlur();
                }}
                placeholder={t('properties.placeholders.typeSelect')}
                error={fieldState.error?.message}
                sheetTitle={t('properties.typeSheetTitle')}
                testID="field-typeChoice"
              />
            )}
          />
          {typeChoice === OTHER_TYPE ? (
            <Field {...fieldProps('typeOther')} label={t('properties.fields.typeOther')} required maxLength={PROPERTY_TYPE_MAX} placeholder={t('properties.placeholders.typeOther')} autoCapitalize="words" />
          ) : null}
          <Field
            {...fieldProps('code')}
            label={t('properties.fields.code')}
            required
            maxLength={50}
            autoCapitalize="characters"
            helperText={t('properties.hints.code')}
            placeholder={t('properties.placeholders.code')}
          />
          <Field {...fieldProps('description')} label={t('propertyForm.descriptionOptional')} multiline placeholder={t('properties.placeholders.description')} />
        </FormSection>
      ) : null}

      {step === 1 ? (
        <FormSection title={t('propertyForm.steps.location')} description={t('propertyForm.locationHint')}>
          <Field {...fieldProps('address')} label={t('properties.fields.address')} required multiline helperText={t('propertyForm.addressHint')} placeholder={t('properties.placeholders.address')} />
          <Field {...fieldProps('city')} label={t('properties.fields.city')} required maxLength={100} autoCapitalize="words" placeholder={t('propertyForm.cityPlaceholder')} />
          <View style={styles.row}>
            <View style={styles.flex}>
              <Controller
                control={control}
                name="state"
                render={({ field, fieldState }) => (
                  <SelectField<string>
                    label={t('properties.fields.state')}
                    required
                    value={field.value}
                    options={stateOptions(existing?.state ?? '').map((s) => ({ value: s, label: s }))}
                    onChange={(v) => {
                      field.onChange(v);
                      field.onBlur();
                    }}
                    placeholder={t('propertyForm.statePlaceholder')}
                    error={fieldState.error?.message}
                    sheetTitle={t('propertyForm.stateSheet')}
                    testID="field-state"
                  />
                )}
              />
            </View>
            <View style={styles.pin}>
              <Field {...fieldProps('pincode')} label={t('properties.fields.pincode')} required maxLength={6} keyboardType="number-pad" placeholder="390007" />
            </View>
          </View>
          <InfoNote text={t('propertyForm.countryNote')} />
        </FormSection>
      ) : null}

      {step === PHOTOS_STEP ? (
        <FormSection title={t('photos.section')} description={t('photos.sectionHint')}>
          <PhotoManager value={photos} onChange={setPhotos} />
        </FormSection>
      ) : null}

      {isReview ? <Review values={values} photos={photos} existing={existing} onEdit={(i) => goTo(i)} /> : null}

      <ConfirmDialog
        visible={discardAction !== null}
        destructive
        title={t('properties.discardTitle')}
        message={t('properties.discardMessage')}
        confirmLabel={t('properties.discard')}
        cancelLabel={t('properties.keepEditing')}
        onConfirm={() => {
          const action = discardAction;
          setDiscardAction(null);
          saved.current = true;
          action?.();
        }}
        onCancel={() => setDiscardAction(null)}
      />
    </Screen>
  );
}

const TYPE_HINT: Record<PropertyTypeChoice, string> = { 'Boys PG': 'boys', 'Girls PG': 'girls', 'Co-living PG': 'coliving', Other: 'other' };

/** Final step: a summary of everything that will be saved, with links back to each section. */
function Review({ values, photos, existing, onEdit }: { values: PropertyFormValues; photos: PhotoSet; existing?: Property; onEdit: (step: number) => void }) {
  const { t } = useTranslation();
  const inventory = useInventoryQuery();
  const stats = existing ? inventory.data?.byProperty[existing.id] : undefined;
  const ordered = orderedForDisplay(photos);
  const hasDevice = photos.photos.some((p) => p.source === 'device');
  const dash = (v: string) => v.trim() || '—';
  const rate = stats ? occupancyRate(stats) : null;

  return (
    <View style={styles.review} testID="form-review">
      <ReviewSection title={t('propertyForm.steps.basics')} onEdit={() => onEdit(0)} testID="review-basics">
        <InfoRow label={t('properties.fields.name')} value={dash(values.name)} />
        <InfoRow label={t('properties.fields.type')} value={dash(resolvePropertyType(values.typeChoice, values.typeOther))} />
        <InfoRow label={t('properties.fields.code')} value={dash(values.code)} />
        <InfoRow label={t('properties.fields.description')} value={dash(values.description)} last />
      </ReviewSection>

      <ReviewSection title={t('propertyForm.steps.location')} onEdit={() => onEdit(1)} testID="review-location">
        <InfoRow label={t('properties.fields.address')} value={dash(values.address)} />
        <InfoRow label={t('properties.fields.city')} value={dash(values.city)} />
        <InfoRow label={t('properties.fields.state')} value={dash(values.state)} />
        <InfoRow label={t('properties.fields.pincode')} value={dash(values.pincode)} last />
      </ReviewSection>

      <ReviewSection title={t('photos.section')} onEdit={() => onEdit(PHOTOS_STEP)} testID="review-photos">
        {ordered.length > 0 ? (
          <View style={styles.thumbs}>
            {ordered.slice(0, 5).map((p, i) => (
              <Image key={p.key} source={{ uri: p.uri }} style={styles.thumb} accessibilityLabel={i === 0 ? t('photos.cover') : t('photos.photoN', { n: i + 1 })} />
            ))}
            {ordered.length > 5 ? (
              <View style={[styles.thumb, styles.more]}>
                <AppText variant="caption" weight="semibold" color={colors.ink2}>
                  +{ordered.length - 5}
                </AppText>
              </View>
            ) : null}
          </View>
        ) : (
          <AppText variant="bodySmall" color={colors.ink2}>
            {t('propertyForm.noPhotos')}
          </AppText>
        )}
        <View style={styles.badges}>
          <Badge label={photos.visibility === 'residents' ? t('photos.residents') : t('photos.private')} tone={photos.visibility === 'residents' ? 'info' : 'neutral'} />
          {hasDevice && !PHOTO_UPLOAD_AVAILABLE ? <Badge label={t('photos.notUploaded')} tone="warning" /> : null}
        </View>
      </ReviewSection>

      <Card style={styles.capacity} testID="review-capacity">
        <AppText variant="overline" color={colors.ink2}>
          {t('propertyForm.capacityTitle')}
        </AppText>
        {stats && stats.beds > 0 ? (
          <>
            <InfoRow label={t('dashboard.buildings')} value={String(stats.buildings)} />
            <InfoRow label={t('dashboard.rooms')} value={String(stats.rooms)} />
            <InfoRow label={t('dashboard.beds')} value={String(stats.beds)} />
            <InfoRow label={t('dashboard.vacant')} value={`${stats.available}${rate !== null ? ` · ${Math.round(rate * 100)}% ${t('propertyForm.occupied')}` : ''}`} last />
          </>
        ) : (
          <AppText variant="bodySmall" color={colors.ink2}>
            {existing ? t('propertyForm.capacityNone') : t('propertyForm.capacityAfterCreate')}
          </AppText>
        )}
      </Card>
    </View>
  );
}

function ReviewSection({ title, onEdit, children, testID }: { title: string; onEdit: () => void; children: ReactNode; testID?: string }) {
  const { t } = useTranslation();
  return (
    <Card style={styles.reviewCard} testID={testID}>
      <View style={styles.reviewHead}>
        <AppText weight="semibold" style={styles.flex}>
          {title}
        </AppText>
        <Pressable accessibilityRole="button" accessibilityLabel={t('propertyForm.editSection', { name: title })} onPress={onEdit} hitSlop={12} testID={`${testID}-edit`}>
          <AppText variant="bodySmall" weight="semibold" color={colors.secondary}>
            {t('common.edit')}
          </AppText>
        </Pressable>
      </View>
      {children}
    </Card>
  );
}

type FieldProps = Omit<TextFieldProps, 'value' | 'onChangeText' | 'onBlur' | 'error'> & {
  control: Control<PropertyFormValues, unknown, PropertyFormOutput>;
  name: FieldPath<PropertyFormValues>;
  onNext: () => void;
};

function Field({ control, name, onNext, multiline, ...rest }: FieldProps) {
  return (
    <Controller
      control={control}
      name={name}
      render={({ field, fieldState }) => (
        <TextField
          {...rest}
          multiline={multiline}
          ref={field.ref}
          testID={`field-${name}`}
          value={field.value}
          onChangeText={field.onChange}
          onBlur={field.onBlur}
          error={fieldState.error?.message}
          returnKeyType={multiline ? 'default' : 'next'}
          submitBehavior={multiline ? undefined : 'submit'}
          onSubmitEditing={multiline ? undefined : onNext}
        />
      )}
    />
  );
}

function InfoNote({ text }: { text: string }) {
  return (
    <View style={styles.note}>
      <Info size={15} color={colors.ink2} />
      <AppText variant="caption" color={colors.ink2} style={styles.flex}>
        {text}
      </AppText>
    </View>
  );
}

function Banner({ tone, text, testID }: { tone: 'warning' | 'danger'; text: string; testID?: string }) {
  const c = tones[tone];
  return (
    <View style={[styles.banner, { backgroundColor: c.bg }]} accessibilityRole="alert" testID={testID}>
      <CircleAlert size={18} color={c.fg} />
      <AppText variant="bodySmall" color={c.fg} style={styles.flex}>
        {text}
      </AppText>
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', gap: spacing.md, alignItems: 'flex-start' },
  flex: { flex: 1, minWidth: 0 },
  cancel: { flex: 0.6 },
  pin: { width: 112 },
  banner: { flexDirection: 'row', gap: spacing.sm, borderRadius: 12, padding: spacing.md, alignItems: 'flex-start' },
  note: { flexDirection: 'row', gap: spacing.sm, alignItems: 'flex-start' },
  review: { gap: spacing.md },
  reviewCard: { gap: spacing.xs, paddingVertical: spacing.md },
  reviewHead: { flexDirection: 'row', alignItems: 'center', marginBottom: spacing.xs },
  thumbs: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, marginVertical: spacing.xs },
  thumb: { width: 56, height: 44, borderRadius: radius.badge + 2, backgroundColor: colors.slate100 },
  more: { alignItems: 'center', justifyContent: 'center' },
  badges: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: spacing.xs },
  capacity: { gap: spacing.xs, paddingVertical: spacing.md },
});
