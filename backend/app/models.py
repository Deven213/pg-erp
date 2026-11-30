"""Imports every model so Base.metadata is complete (used by Alembic and tests)."""

from app.common.models import Base
from app.modules.auth.models import RefreshToken
from app.modules.beds.models import Bed
from app.modules.buildings.models import Building
from app.modules.floors.models import Floor
from app.modules.permissions.models import Permission
from app.modules.properties.models import Property
from app.modules.role_permissions.models import RolePermission
from app.modules.roles.models import Role
from app.modules.room_amenities.models import RoomAmenity
from app.modules.rooms.models import Room
from app.modules.tenants.models import Tenant
from app.modules.user_roles.models import UserRole
from app.modules.users.models import User

__all__ = [
    "Base",
    "Bed",
    "Building",
    "Floor",
    "Permission",
    "Property",
    "RefreshToken",
    "Role",
    "RolePermission",
    "Room",
    "RoomAmenity",
    "Tenant",
    "User",
    "UserRole",
]
