"""All /api/v1 routes. Add a module by including its router here — nothing else changes."""

from fastapi import APIRouter

from app.modules.auth.router import router as auth
from app.modules.beds.router import router as beds
from app.modules.buildings.router import router as buildings
from app.modules.floors.router import router as floors
from app.modules.permissions.router import router as permissions
from app.modules.properties.router import router as properties
from app.modules.role_permissions.router import router as role_permissions
from app.modules.roles.router import router as roles
from app.modules.room_amenities.router import router as room_amenities
from app.modules.rooms.router import router as rooms
from app.modules.tenants.router import router as tenants
from app.modules.user_roles.router import router as user_roles
from app.modules.users.router import router as users

api_router = APIRouter(prefix="/api/v1")
for r in (
    auth,
    tenants,
    users,
    roles,
    permissions,
    properties,
    buildings,
    floors,
    rooms,
    beds,
    room_amenities,
    user_roles,
    role_permissions,
):
    api_router.include_router(r)
