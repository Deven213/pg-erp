# Property type & photos: backend status and required changes

Checked against `openapi-v0.1.0.json` (28 paths) on 27 Nov 2026.

## What the API has today

| Question | Answer from the spec | What the app does |
|---|---|---|
| Accepted `property_type` values | `PropertyUpsert.property_type` is a free string, 1–50 chars. **No enum anywhere in the spec.** | The dropdown saves the label exactly as shown: `Boys PG`, `Girls PG`, `Co-living PG`, or the owner's own text for **Other**. Older values that aren't options (e.g. `Co-living`) open under Other and are saved unchanged. |
| File / photo upload endpoint | **None.** No path mentions upload/file/media/image, and no `multipart/form-data` request exists. | Photos can be picked (gallery or camera), previewed, ordered, set as cover and removed, but they **stay on the phone** and are labelled "Not uploaded · on this phone only". They are never sent to the server. |
| Photo URL on the property | One field: `PropertyUpsert.image_url` (string or null). No collection. | An existing `http(s)` `image_url` is shown as the cover and kept on every edit. Removing it saves `image_url: null`, the only photo change the API supports. Device file paths are never written to `image_url`. |
| Photo visibility (residents vs owner) | **No field.** | The choice defaults to **Private** and is kept on the phone only. Nothing reaches residents. |
| Resident access to property photos | No resident photo endpoint. | The Resident app has no photo screens. |

## Backend changes needed

1. **Upload endpoint.** For example `POST /api/v1/properties/{id}/photos` (`multipart/form-data`, field `file`). It should:
   - check the caller owns the property;
   - accept JPEG/PNG/HEIC/WebP up to an agreed size;
   - return the created photo record.
2. **Photo collection on the property.** For example a `PropertyPhoto` resource `{ id, property_id, url, sort_order, is_cover, created_at }`, with:
   - `GET /api/v1/properties/{id}/photos`;
   - `DELETE /api/v1/properties/{id}/photos/{photo_id}`;
   - `PATCH /api/v1/properties/{id}/photos/order` (`{ photo_ids: [...] }`) and a way to set the cover.

   Decide whether `image_url` becomes the cover URL or is retired.
3. **Visibility setting.** For example `photos_visible_to_residents: boolean` on the property, **defaulting to false**.
4. **Resident authorization, enforced on the server.** A resident endpoint (for example `GET /api/v1/resident/property/photos`) must:
   - return photos **only** for the property the resident is currently assigned to;
   - return them **only** when visibility is on;
   - otherwise return 403, or an empty list.

   Owner-only photos must never appear in any resident response. Photo URLs should be signed or short-lived, so a copied URL can't be shared publicly.
5. **Confirm the property response shape** (still unverified): field names, and whether `image_url` is returned.

## What the app needs to switch on uploads

- Implement `uploadPropertyPhoto` in `mobile/src/features/properties/photos.ts` and set `PHOTO_UPLOAD_AVAILABLE = true`.
- The photo rows already show uploading progress, a "Saved on server" state and per-photo error messages.
- Replace the on-phone store (`useLocalPhotos`) with the server photo list.
