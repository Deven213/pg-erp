import { addPhotos, emptyPhotoSet, imageUrlToSave, MAX_PHOTOS, movePhoto, orderedForDisplay, photoSetFor, removePhoto, setCover, setVisibility, useLocalPhotos } from '../photos';
import { resolvePropertyType, splitPropertyType } from '../propertyType';

const pick = (n: number) => Array.from({ length: n }, (_, i) => ({ uri: `file:///photo-${i + 1}.jpg`, width: 100, height: 80 }));

describe('photo set', () => {
  it('starts empty and private', () => {
    expect(emptyPhotoSet()).toEqual({ photos: [], coverKey: null, visibility: 'private' });
  });

  it('adds photos, makes the first the cover, and stops at the limit', () => {
    const { set } = addPhotos(emptyPhotoSet(), pick(2));
    expect(set.photos).toHaveLength(2);
    expect(set.coverKey).toBe(set.photos[0]!.key);
    expect(set.photos.every((p) => p.source === 'device' && p.upload.state === 'notUploaded')).toBe(true);
    const full = addPhotos(set, pick(MAX_PHOTOS));
    expect(full.set.photos).toHaveLength(MAX_PHOTOS);
    expect(full.skipped).toBe(2);
  });

  it('sets the cover, reorders and removes, moving the cover if it is removed', () => {
    let { set } = addPhotos(emptyPhotoSet(), pick(3));
    const [a, b, c] = set.photos.map((p) => p.key);
    set = setCover(set, c!);
    expect(orderedForDisplay(set).map((p) => p.key)).toEqual([c, a, b]);
    set = movePhoto(set, a!, 1);
    expect(set.photos.map((p) => p.key)).toEqual([b, a, c]);
    expect(movePhoto(set, b!, -1)).toBe(set);
    set = removePhoto(set, c!);
    expect(set.coverKey).toBe(b);
    expect(setVisibility(set, 'residents').visibility).toBe('residents');
  });

  it('shows the server image and never saves a device path as image_url', () => {
    const server = photoSetFor('https://cdn.example.com/p.jpg', undefined);
    expect(server.photos).toEqual([expect.objectContaining({ source: 'server', upload: { state: 'uploaded' } })]);
    expect(imageUrlToSave(server)).toBe('https://cdn.example.com/p.jpg');
    expect(imageUrlToSave(addPhotos(emptyPhotoSet(), pick(1)).set)).toBeNull();
    expect(photoSetFor('/local/path.jpg', undefined).photos).toEqual([]);
  });

  it('remembers device photos, order, cover and a removed server photo per property', () => {
    const base = photoSetFor('https://cdn.example.com/p.jpg', undefined);
    let { set } = addPhotos(base, pick(1));
    const device = set.photos[1]!.key;
    set = setCover(movePhoto(set, device, -1), device);
    useLocalPhotos.getState().save('p-1', set, true);
    const again = photoSetFor('https://cdn.example.com/p.jpg', useLocalPhotos.getState().byProperty['p-1']);
    expect(again.photos.map((p) => p.source)).toEqual(['device', 'server']);
    expect(again.coverKey).toBe(device);
    useLocalPhotos.getState().save('p-1', removePhoto(again, 'server-image'), true);
    expect(photoSetFor('https://cdn.example.com/p.jpg', useLocalPhotos.getState().byProperty['p-1']).photos.map((p) => p.source)).toEqual(['device']);
    useLocalPhotos.getState().clear();
  });
});

describe('property type values', () => {
  it('maps stored values to the dropdown without rewriting them', () => {
    expect(splitPropertyType('Girls PG')).toEqual({ typeChoice: 'Girls PG', typeOther: '' });
    expect(splitPropertyType('Co-living')).toEqual({ typeChoice: 'Other', typeOther: 'Co-living' });
    expect(splitPropertyType('')).toEqual({ typeChoice: '', typeOther: '' });
    expect(resolvePropertyType('Other', ' Hostel ')).toBe('Hostel');
    expect(resolvePropertyType('Co-living PG', 'ignored')).toBe('Co-living PG');
    expect(resolvePropertyType('Nope', '')).toBe('');
  });
});
