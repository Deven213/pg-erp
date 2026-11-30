import { useState } from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import * as ImagePicker from 'expo-image-picker';

import '@/i18n';
import { PhotoManager } from '../PhotoManager';
import { emptyPhotoSet, type PhotoSet } from '../photos';

const metrics = { frame: { x: 0, y: 0, width: 390, height: 844 }, insets: { top: 0, left: 0, right: 0, bottom: 0 } };
const library = ImagePicker.launchImageLibraryAsync as jest.Mock;
const camera = ImagePicker.launchCameraAsync as jest.Mock;
const cameraPerm = ImagePicker.requestCameraPermissionsAsync as jest.Mock;
const asset = (n: number) => ({ uri: `file:///p${n}.jpg`, width: 400, height: 300 });

let latest: PhotoSet = emptyPhotoSet();
function Harness() {
  const [set, setSet] = useState<PhotoSet>(emptyPhotoSet());
  return (
    <PhotoManager
      value={set}
      onChange={(next) => {
        latest = next;
        setSet(next);
      }}
    />
  );
}
const renderManager = () =>
  render(
    <SafeAreaProvider initialMetrics={metrics}>
      <Harness />
    </SafeAreaProvider>,
  );

beforeEach(() => {
  latest = emptyPhotoSet();
  library.mockReset();
  camera.mockReset();
  cameraPerm.mockReset().mockResolvedValue({ granted: true });
});

describe('PhotoManager', () => {
  it('is optional: starts empty, private, and says upload is pending on the server', async () => {
    await renderManager();
    expect(screen.getByTestId('photos-empty')).toBeTruthy();
    expect(screen.getByTestId('photos-pending-backend')).toBeTruthy();
    expect(screen.getByTestId('visibility-private').props.accessibilityState).toMatchObject({ checked: true });
    expect(screen.getByTestId('visibility-residents').props.accessibilityState).toMatchObject({ checked: false });
  });

  it('adds several photos from the gallery and marks them as not uploaded', async () => {
    library.mockResolvedValue({ canceled: false, assets: [asset(1), asset(2), asset(3)] });
    await renderManager();
    await fireEvent.press(screen.getByTestId('photos-gallery'));
    await waitFor(() => expect(screen.getByTestId('photo-row-2')).toBeTruthy());
    expect(library).toHaveBeenCalledWith(expect.objectContaining({ allowsMultipleSelection: true, mediaTypes: ['images'] }));
    expect(screen.getAllByText('Not uploaded · on this phone only')).toHaveLength(3);
    expect(screen.getByText('Cover photo')).toBeTruthy();
  });

  it('changes the cover, reorders and removes photos', async () => {
    library.mockResolvedValue({ canceled: false, assets: [asset(1), asset(2), asset(3)] });
    await renderManager();
    await fireEvent.press(screen.getByTestId('photos-gallery'));
    await waitFor(() => expect(screen.getByTestId('photo-row-2')).toBeTruthy());
    const [a, b, c] = latest.photos.map((p) => p.uri);

    await fireEvent.press(screen.getByTestId('photo-cover-2'));
    expect(latest.photos.find((p) => p.key === latest.coverKey)!.uri).toBe(c);

    await fireEvent.press(screen.getByTestId('photo-down-0'));
    expect(latest.photos.map((p) => p.uri)).toEqual([b, a, c]);
    expect(screen.getByTestId('photo-up-0').props.accessibilityState).toMatchObject({ disabled: true });

    await fireEvent.press(screen.getByTestId('photo-remove-2'));
    expect(latest.photos.map((p) => p.uri)).toEqual([b, a]);
    expect(latest.coverKey).toBe(latest.photos[0]!.key);
  });

  it('takes a photo with the camera, and explains when camera access is off', async () => {
    camera.mockResolvedValue({ canceled: false, assets: [asset(9)] });
    await renderManager();
    await fireEvent.press(screen.getByTestId('photos-camera'));
    await waitFor(() => expect(latest.photos).toHaveLength(1));

    cameraPerm.mockResolvedValue({ granted: false });
    await fireEvent.press(screen.getByTestId('photos-camera'));
    expect(await screen.findByText(/Camera access is off/)).toBeTruthy();
    expect(latest.photos).toHaveLength(1);
  });

  it('shows an error when the gallery cannot open, and adds nothing on cancel', async () => {
    library.mockResolvedValueOnce({ canceled: true, assets: null }).mockRejectedValueOnce(new Error('boom'));
    await renderManager();
    await fireEvent.press(screen.getByTestId('photos-gallery'));
    await waitFor(() => expect(library).toHaveBeenCalledTimes(1));
    expect(latest.photos).toHaveLength(0);
    await fireEvent.press(screen.getByTestId('photos-gallery'));
    expect(await screen.findByText(/Couldn.t open your photos/)).toBeTruthy();
  });

  it('switches resident visibility and says it is not live on the server yet', async () => {
    await renderManager();
    await fireEvent.press(screen.getByTestId('visibility-residents'));
    expect(latest.visibility).toBe('residents');
    expect(screen.getByTestId('visibility-pending')).toBeTruthy();
    await fireEvent.press(screen.getByTestId('visibility-private'));
    expect(latest.visibility).toBe('private');
  });
});
