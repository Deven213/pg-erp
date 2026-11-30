"""Roles and the authenticated principal.

Role names live in the `roles` table. Existing roles (Supabase, Dec 2026): owner, manager, accountant, caretaker,
super_admin. Compared case-insensitively. accountant/caretaker get no management access until a permission matrix
is agreed. There is no resident role yet (residents arrive with Phase 8).
"""

import uuid
from dataclasses import dataclass, field

SUPER_ADMIN = "super_admin"
OWNER = "owner"
MANAGER = "manager"  # owner-appointed manager with full business access
ADMIN = "admin"  # alias accepted for compatibility; not present in the database today
ACCOUNTANT = "accountant"
CARETAKER = "caretaker"
RESIDENT = "resident"

#: Roles allowed to manage a business's own data (properties, structure, users).
MANAGE_ROLES = frozenset({OWNER, MANAGER, ADMIN})


@dataclass(frozen=True)
class Principal:
    user_id: uuid.UUID
    tenant_id: uuid.UUID | None
    roles: frozenset[str] = field(default_factory=frozenset)

    @property
    def is_super_admin(self) -> bool:
        return SUPER_ADMIN in self.roles

    @property
    def can_manage_business(self) -> bool:
        return self.is_super_admin or bool(self.roles & MANAGE_ROLES)


def normalise_role(name: str) -> str:
    return name.strip().lower().replace(" ", "_").replace("-", "_")
