import { useState } from 'react';
import { Image, Pressable, StyleSheet, View } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { ArrowDown, ArrowUp, Camera, CircleAlert, CloudOff, ImagePlus, Lock, Star, Trash2, Users } from 'lucide-react-native';
import { useTranslation } from 'react-i18next';
import type { LucideIcon } from 'lucide-react-native';

import { AppText } from '@/components/common/AppText';
import { ProgressBar } from '@/components/common/Blocks';
import { Button } from '@/components/common/Button';
import { colors, radius, spacing, tones } from '@/theme';
import { addPhotos, MAX_PHOTOS, movePhoto, PHOTO_UPLOAD_AVAILABLE, removePhoto, setCover, setVisibility, type PhotoSet, type PhotoVisibility, type PropertyPhoto } from './photos';

type Props = { value: PhotoSet; onChange: (next: PhotoSet) => void };

/** Optional photos for a property: pick, capture, preview, cover, order, remove, and resident visibility. */
export function PhotoManager({ value, onChange }: Props) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState<null | 'library' | 'camera'>(null);
  const [message, setMessage] = useState<string | null>(null);
  const full = value.photos.length >= MAX_PHOTOS;

  const take = (assets: ImagePicker.ImagePickerAsset[]) => {
    const { set, skipped } = addPhotos(value, assets.map((a) => ({ uri: a.uri, width: a.width, height: a.height })));
    onChange(set);
    setMessage(skipped > 0 ? t('photos.limitReached', { max: MAX_PHOTOS }) : null);
  };

  const pickFromLibrary = async () => {
    setBusy('library');
    setMessage(null);
    try {
      const res = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ['images'],
        allowsMultipleSelection: true,
        selectionLimit: Math.max(1, MAX_PHOTOS - value.photos.length),
        orderedSelection: true,
        quality: 0.8,
      });
      if (!res.canceled) take(res.assets);
    } catch {
      setMessage(t('photos.pickError'));
    } finally {
      setBusy(null);
    }
  };

  const takePhoto = async () => {
    setBusy('camera');
    setMessage(null);
    try {
      const perm = await ImagePicker.requestCameraPermissionsAsync();
      if (!perm.granted) {
        setMessage(t('photos.cameraDenied'));
        return;
      }
      const res = await ImagePicker.launchCameraAsync({ mediaTypes: ['images'], quality: 0.8 });
      if (!res.canceled) take(res.assets);
    } catch {
      setMessage(t('photos.cameraError'));
    } finally {
      setBusy(null);
    }
  };

  return (
    <View style={styles.wrap} testID="photo-manager">
      {!PHOTO_UPLOAD_AVAILABLE ? (
        <View style={styles.notice} testID="photos-pending-backend">
          <CloudOff size={16} color={tones.warning.fg} />
          <AppText variant="caption" color={tones.warning.fg} style={styles.flex}>
            {t('photos.pendingBackend')}
          </AppText>
        </View>
      ) : null}

      <View style={styles.actions}>
        <Button label={t('photos.gallery')} icon={ImagePlus} variant="secondary" size="sm" style={styles.flex} onPress={() => void pickFromLibrary()} loading={busy === 'library'} disabled={full || busy !== null} testID="photos-gallery" />
        <Button label={t('photos.camera')} icon={Camera} variant="secondary" size="sm" style={styles.flex} onPress={() => void takePhoto()} loading={busy === 'camera'} disabled={full || busy !== null} testID="photos-camera" />
      </View>

      {message ? (
        <View style={[styles.notice, { backgroundColor: tones.danger.bg }]} accessibilityRole="alert" testID="photos-message">
          <CircleAlert size={16} color={tones.danger.fg} />
          <AppText variant="caption" color={tones.danger.fg} style={styles.flex}>
            {message}
          </AppText>
        </View>
      ) : null}

      {value.photos.length === 0 ? (
        <View style={styles.empty} testID="photos-empty">
          <AppText variant="bodySmall" color={colors.ink2} align="center">
            {t('photos.empty')}
          </AppText>
        </View>
      ) : (
        <View style={styles.list}>
          <AppText variant="caption" color={colors.ink2}>
            {t('photos.count', { count: value.photos.length, max: MAX_PHOTOS })}
          </AppText>
          {value.photos.map((p, i) => (
            <PhotoRow
              key={p.key}
              photo={p}
              index={i}
              total={value.photos.length}
              cover={value.coverKey === p.key}
              onCover={() => onChange(setCover(value, p.key))}
              onMove={(dir) => onChange(movePhoto(value, p.key, dir))}
              onRemove={() => onChange(removePhoto(value, p.key))}
            />
          ))}
        </View>
      )}

      <View style={styles.visibility}>
        <AppText variant="bodySmall" weight="medium" color={colors.ink2}>
          {t('photos.visibilityQuestion')}
        </AppText>
        <View accessibilityRole="radiogroup" style={styles.visOptions}>
          <VisibilityOption icon={Lock} value="private" current={value.visibility} title={t('photos.private')} description={t('photos.privateHint')} onSelect={(v) => onChange(setVisibility(value, v))} />
          <VisibilityOption icon={Users} value="residents" current={value.visibility} title={t('photos.residents')} description={t('photos.residentsHint')} onSelect={(v) => onChange(setVisibility(value, v))} />
        </View>
        {value.visibility === 'residents' && !PHOTO_UPLOAD_AVAILABLE ? (
          <AppText variant="caption" color={tones.warning.fg} testID="visibility-pending">
            {t('photos.visibilityPending')}
          </AppText>
        ) : null}
      </View>
    </View>
  );
}

function PhotoRow({ photo, index, total, cover, onCover, onMove, onRemove }: { photo: PropertyPhoto; index: number; total: number; cover: boolean; onCover: () => void; onMove: (dir: -1 | 1) => void; onRemove: () => void }) {
  const { t } = useTranslation();
  const name = t('photos.photoN', { n: index + 1 });
  return (
    <View style={[styles.row, cover && styles.rowCover]} testID={`photo-row-${index}`}>
      <Image source={{ uri: photo.uri }} style={styles.thumb} accessibilityIgnoresInvertColors accessibilityLabel={name} />
      <View style={styles.flex}>
        <AppText variant="bodySmall" weight="semibold">
          {cover ? t('photos.cover') : name}
        </AppText>
        <UploadStatus photo={photo} />
      </View>
      <RowButton icon={Star} label={cover ? t('photos.isCover') : t('photos.makeCover')} active={cover} onPress={onCover} testID={`photo-cover-${index}`} />
      <RowButton icon={ArrowUp} label={t('photos.moveUp')} disabled={index === 0} onPress={() => onMove(-1)} testID={`photo-up-${index}`} />
      <RowButton icon={ArrowDown} label={t('photos.moveDown')} disabled={index === total - 1} onPress={() => onMove(1)} testID={`photo-down-${index}`} />
      <RowButton icon={Trash2} label={t('photos.remove')} danger onPress={onRemove} testID={`photo-remove-${index}`} />
    </View>
  );
}

function UploadStatus({ photo }: { photo: PropertyPhoto }) {
  const { t } = useTranslation();
  const u = photo.upload;
  if (u.state === 'uploading') {
    return (
      <View style={{ gap: 3 }}>
        <AppText variant="caption" color={colors.ink2}>
          {t('photos.uploading', { pct: Math.round(u.progress * 100) })}
        </AppText>
        <ProgressBar value={u.progress} />
      </View>
    );
  }
  if (u.state === 'failed') return <AppText variant="caption" color={colors.red}>{u.message}</AppText>;
  if (u.state === 'uploaded') return <AppText variant="caption" color={colors.green}>{t('photos.saved')}</AppText>;
  return (
    <AppText variant="caption" color={tones.warning.fg}>
      {t('photos.notUploaded')}
    </AppText>
  );
}

function RowButton({ icon: Icon, label, onPress, disabled, active, danger, testID }: { icon: LucideIcon; label: string; onPress: () => void; disabled?: boolean; active?: boolean; danger?: boolean; testID?: string }) {
  const color = disabled ? colors.disabled : danger ? colors.red : active ? colors.accentDark : colors.ink2;
  return (
    <Pressable
      testID={testID}
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: !!disabled, selected: !!active }}
      disabled={disabled}
      onPress={onPress}
      hitSlop={4}
      style={({ pressed }) => [styles.rowBtn, active && { backgroundColor: colors.accentSoft }, pressed && { opacity: 0.6 }]}
    >
      <Icon size={17} color={color} fill={active ? colors.accent : 'transparent'} />
    </Pressable>
  );
}

function VisibilityOption({ icon: Icon, value, current, title, description, onSelect }: { icon: LucideIcon; value: PhotoVisibility; current: PhotoVisibility; title: string; description: string; onSelect: (v: PhotoVisibility) => void }) {
  const on = value === current;
  return (
    <Pressable
      testID={`visibility-${value}`}
      accessibilityRole="radio"
      accessibilityState={{ checked: on }}
      accessibilityLabel={title}
      onPress={() => onSelect(value)}
      style={[styles.visOption, on && styles.visOn]}
    >
      <Icon size={18} color={on ? colors.brand : colors.ink2} />
      <View style={styles.flex}>
        <AppText variant="bodySmall" weight="semibold">
          {title}
        </AppText>
        <AppText variant="caption" color={colors.ink2}>
          {description}
        </AppText>
      </View>
      <View style={[styles.radio, on && styles.radioOn]}>{on ? <View style={styles.radioDot} /> : null}</View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.md },
  flex: { flex: 1, minWidth: 0 },
  actions: { flexDirection: 'row', gap: spacing.sm },
  notice: { flexDirection: 'row', gap: spacing.sm, alignItems: 'flex-start', backgroundColor: tones.warning.bg, borderRadius: radius.input, padding: spacing.md },
  empty: { borderWidth: 1, borderStyle: 'dashed', borderColor: colors.slate100, borderRadius: radius.input, paddingVertical: spacing.lg, paddingHorizontal: spacing.md },
  list: { gap: spacing.sm },
  row: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm, padding: spacing.sm, borderRadius: radius.input, borderWidth: 1, borderColor: colors.stroke },
  rowCover: { borderColor: colors.accent, backgroundColor: colors.accentSoft },
  thumb: { width: 64, height: 48, borderRadius: 8, backgroundColor: colors.slate100 },
  rowBtn: { width: 34, height: 34, borderRadius: 10, alignItems: 'center', justifyContent: 'center' },
  visibility: { gap: spacing.sm },
  visOptions: { gap: spacing.sm },
  visOption: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, padding: spacing.md, borderRadius: radius.input, borderWidth: 1, borderColor: colors.slate100 },
  visOn: { borderColor: colors.brand, backgroundColor: colors.brandSoft },
  radio: { width: 20, height: 20, borderRadius: 10, borderWidth: 2, borderColor: colors.slate100, alignItems: 'center', justifyContent: 'center' },
  radioOn: { borderColor: colors.brand },
  radioDot: { width: 10, height: 10, borderRadius: 5, backgroundColor: colors.brand },
});
