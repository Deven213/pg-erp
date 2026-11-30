"""Request dependencies: database session and the authenticated principal."""

import uuid
from typing import Annotated

import jwt
from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AuthFailed, AuthRequired, Forbidden
from app.core.permissions import Principal, normalise_role
from app.core.security import decode_access_token
from app.modules.users.repository import UserRepository

DbSession = Annotated[Session, Depends(get_db)]


def _bearer_token(request: Request) -> str:
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise AuthRequired()
    return token.strip()


def get_principal(request: Request, db: DbSession) -> Principal:
    """Validates the access token AND re-checks the user in the database, so deactivated users lose
    access immediately and roles/business always come from the server, never from the request."""
    token = _bearer_token(request)
    try:
        payload = decode_access_token(token)
        user_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise AuthFailed() from exc
    user = UserRepository(db).get_active(user_id)
    if user is None:
        raise AuthFailed()
    roles = frozenset(normalise_role(r) for r in UserRepository(db).role_names(user.id))
    return Principal(user_id=user.id, tenant_id=user.tenant_id, roles=roles)


CurrentPrincipal = Annotated[Principal, Depends(get_principal)]


def require_manager(principal: CurrentPrincipal) -> Principal:
    if not principal.can_manage_business:
        raise Forbidden()
    return principal


def require_super_admin(principal: CurrentPrincipal) -> Principal:
    if not principal.is_super_admin:
        raise Forbidden()
    return principal


ManagerPrincipal = Annotated[Principal, Depends(require_manager)]
SuperAdminPrincipal = Annotated[Principal, Depends(require_super_admin)]
