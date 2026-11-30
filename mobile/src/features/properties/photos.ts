/**
 * Property photos.
 *
 * BACKEND STATUS (OpenAPI v0.1.0): there is NO upload endpoint (no multipart/file path at all), the property
 * record has only one `image_url` string, and there is no photo-visibility field. So:
 *   • Photos picked on the phone stay on the phone ("device" photos). They are never sent to the server and
 *     their local file paths are never written to `image_url`.
 *   • An existing server `image_url` (http/https) is shown as a "server" photo and kept on every edit unless the
 *     owner removes it, which saves `image_url: null` — the only photo change the API supports today.
 *   • Resident visibility is stored with the device photos only; nothing reaches residents. The resident app has
 *     no photo screens, and resident access must be enforced by the server once photos exist there.
 * When an upload endpoint exists, implement `uploadPropertyPhoto` and flip PHOTO_UPLOAD_AVAILABLE.
 */
import { create } from 'zustand';

export const PHOTO_UPLOAD_AVAILABLE = false;
export const MAX_PHOTOS = 10;

export type PhotoVisibility = 'private' | 'residents';

export type UploadState =
  | { state: 'notUploaded' }
  | { state: 'uploading'; progress: number }
  | { state: 'failed'; message: string }
  | { state: 'uploaded' };

export type PropertyPhoto = {
  key: string;
  uri: string;
  width?: number;
  height?: number;
  /** server = the property's image_url; device = picked on this phone, not uploaded. */
  source: 'server' | 'device';
  upload: UploadState;
};

export type PhotoSet = { photos: PropertyPhoto[]; coverKey: string | null; visibility: PhotoVisibility };

export const SERVER_PHOTO_KEY = 'server-image';
export const emptyPhotoSet = (): PhotoSet => ({ photos: [], coverKey: null, visibility: 'private' });

/** Only real web URLs can be displayed or kept as the server photo. */
export const isRemoteUrl = (v: string | null | undefined): v is string => !!v && /^https?:\/\//i.test(v.trim());

let seq = 0;
const newKey = () => `device-${Date.now().toString(36)}-${(seq += 1)}`;

export type PickedAsset = { uri: string; width?: number; height?: number };

/** Adds picked photos up to MAX_PHOTOS. The first photo becomes the cover if none is set. */
export function addPhotos(set: PhotoSet, assets: PickedAsset[]): { set: PhotoSet; skipped: number } {
  const room = Math.max(0, MAX_PHOTOS - set.photos.length);
  const taken = assets.slice(0, room).map<PropertyPhoto>((a) => ({ key: newKey(), uri: a.uri, width: a.width, height: a.height, source: 'device', upload: { state: 'notUploaded' } }));
  const photos = [...set.photos, ...taken];
  return { set: { ...set, photos, coverKey: set.coverKey ?? photos[0]?.key ?? null }, skipped: assets.length - taken.length };
}

export function removePhoto(set: PhotoSet, key: string): PhotoSet {
  const photos = set.photos.filter((p) => p.key !== key);
  const coverKey = set.coverKey === key ? (photos[0]?.key ?? null) : set.coverKey;
  return { ...set, photos, coverKey };
}

export function setCover(set: PhotoSet, key: string): PhotoSet {
  return set.photos.some((p) => p.key === key) ? { ...set, coverKey: key } : set;
}

export function movePhoto(set: PhotoSet, key: string, dir: -1 | 1): PhotoSet {
  const i = set.photos.findIndex((p) => p.key === key);
  const j = i + dir;
  if (i < 0 || j < 0 || j >= set.photos.length) return set;
  const photos = [...set.photos];
  [photos[i], photos[j]] = [photos[j]!, photos[i]!];
  return { ...set, photos };
}

export const setVisibility = (set: PhotoSet, visibility: PhotoVisibility): PhotoSet => ({ ...set, visibility });

/** Cover first, then the rest in the owner's order. */
export function orderedForDisplay(set: PhotoSet): PropertyPhoto[] {
  const cover = set.photos.find((p) => p.key === set.coverKey);
  return cover ? [cover, ...set.photos.filter((p) => p !== cover)] : set.photos;
}

/** Combines the server photo (image_url) with photos kept on this phone for one property. */
export function photoSetFor(imageUrl: string | null, local: LocalPhotoRecord | undefined): PhotoSet {
  const base: LocalPhotoRecord = local ?? emptyPhotoSet();
  const devicePhotos = base.photos.filter((p) => p.source === 'device');
  const server: PropertyPhoto[] = isRemoteUrl(imageUrl) && !base.serverRemoved ? [{ key: SERVER_PHOTO_KEY, uri: imageUrl.trim(), source: 'server', upload: { state: 'uploaded' } }] : [];
  const photos = [...server, ...devicePhotos];
  const order = base.order ?? [];
  photos.sort((a, b) => rank(order, a.key) - rank(order, b.key));
  const coverKey = base.coverKey && photos.some((p) => p.key === base.coverKey) ? base.coverKey : (photos[0]?.key ?? null);
  return { photos, coverKey, visibility: base.visibility };
}
const rank = (order: string[], key: string) => {
  const i = order.indexOf(key);
  return i < 0 ? Number.MAX_SAFE_INTEGER : i;
};

/** What the server can store: the server photo's URL if it's still there, otherwise null. */
export function imageUrlToSave(set: PhotoSet): string | null {
  return set.photos.find((p) => p.source === 'server')?.uri ?? null;
}

/** Local record per property, in memory only (cleared on sign-out). */
export type LocalPhotoRecord = PhotoSet & { order?: string[]; serverRemoved?: boolean };

type LocalPhotosState = {
  byProperty: Record<string, LocalPhotoRecord>;
  save: (propertyId: string, set: PhotoSet, hadServerPhoto: boolean) => void;
  clear: () => void;
};

export const useLocalPhotos = create<LocalPhotosState>((setState) => ({
  byProperty: {},
  save: (propertyId, set, hadServerPhoto) =>
    setState((s) => ({
      byProperty: {
        ...s.byProperty,
        [propertyId]: {
          ...set,
          photos: set.photos.filter((p) => p.source === 'device'),
          order: set.photos.map((p) => p.key),
          serverRemoved: hadServerPhoto && !set.photos.some((p) => p.source === 'server'),
        },
      },
    })),
  clear: () => setState({ byProperty: {} }),
}));

/** True when the set differs from what is already saved (used for the unsaved-changes prompt). */
export function photoSetsEqual(a: PhotoSet, b: PhotoSet): boolean {
  return a.visibility === b.visibility && a.coverKey === b.coverKey && a.photos.map((p) => p.key).join() === b.photos.map((p) => p.key).join();
}
