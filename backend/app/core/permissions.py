"""Roles and the authenticated principal.

Role names are stored in the `roles` table (RoleUpsert.name). The backend compares them case-insensitively.
The mobile app maps `owner` and `resident` to its two experiences; `super_admin` is platform staff.
"""

import uuid
from dataclasses import dataclass, field

SUPER_ADMIN = "super_admin"
OWNER = "owner"
ADMIN = "admin"  # owner-appointed manager with full business access (optional)
RESIDENT = "resident"

#: Roles allowed to manage a business's own data (properties, structure, users).
MANAGE_ROLES = frozenset({OWNER, ADMIN})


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
