/**
 * What each app role may do in the UI. This MIRRORS the backend (backend/app/core/permissions.py and each
 * module's router dependencies); it never grants more. The backend remains the real enforcement — these flags only
 * hide actions that would be refused anyway.
 *
 * Backend today (Dec 2026): owner and manager are both in MANAGE_ROLES, so for every existing endpoint they have the
 * same access (properties, buildings/floors/rooms/beds, users, role assignments). There are no owner-only endpoints
 * yet, so there is nothing to withhold from a manager. Add an owner-only capability here only when the backend
 * enforces it.
 */
import { useSession } from '@/auth/session';
import { useUiPreview } from '@/dev/uiPreview';
import type { AppRole } from './authContract';

export type Capability =
  /** GET /properties, /buildings, /floors, /rooms, /beds (backend: require_manager). */
  | 'properties.view'
  /** POST and DELETE on /properties and the structure endpoints (backend: require_manager). */
  | 'properties.manage';

const GRANTS: Record<AppRole, readonly Capability[]> = {
  owner: ['properties.view', 'properties.manage'],
  manager: ['properties.view', 'properties.manage'],
  resident: [],
  unknown: [],
};

export function can(role: AppRole, capability: Capability): boolean {
  return GRANTS[role].includes(capability);
}

/** Roles that use the management (Owner) navigation. */
export function usesManagementApp(role: AppRole): boolean {
  return role === 'owner' || role === 'manager';
}

/** The role the UI is acting as: the signed-in role, or the development UI-preview role. */
export function useEffectiveRole(): AppRole {
  const status = useSession((s) => s.status);
  const role = useSession((s) => s.role);
  const previewRole = useUiPreview((s) => s.role);
  if (status !== 'signedIn' && previewRole) return previewRole;
  return status === 'signedIn' ? role : 'unknown';
}

export function useCan(capability: Capability): boolean {
  return can(useEffectiveRole(), capability);
}
