"""Tenant (business) isolation helpers. Every business query passes through one of these.

The business id always comes from the authenticated principal — never from the request body.
Super admins see all businesses.
"""

import uuid
from typing import Any

from sqlalchemy import Select
from sqlalchemy.orm import Session

from app.core.exceptions import Forbidden, NotFound
from app.core.permissions import Principal
from app.modules.tenants.models import Tenant


def restrict(stmt: Select, principal: Principal, tenant_column: Any) -> Select:
    """Adds `tenant_column = caller's business` unless the caller is a super admin."""
    if principal.is_super_admin:
        return stmt
    if principal.tenant_id is None:
        return stmt.where(False)  # no business → nothing visible
    return stmt.where(tenant_column == principal.tenant_id)


def check_tenant_write(db: Session, principal: Principal, data: dict[str, Any], existing: Any) -> None:
    """For tables with their own tenant_id: callers may only write into their own business,
    and may not move a record to another business."""
    requested = data.get("tenant_id")
    if principal.is_super_admin:
        tenant = db.get(Tenant, requested) if requested is not None else None
        if requested is not None and (tenant is None or tenant.is_deleted):
            raise NotFound("The business was not found.")
        return
    if requested is not None and requested != principal.tenant_id:
        raise Forbidden("You can only manage records in your own business.")
    if existing is not None and getattr(existing, "tenant_id", None) != principal.tenant_id:
        raise NotFound()


def require_parent(parent_service: Any, parent_id: uuid.UUID | None, label: str) -> None:
    """The parent (e.g. the property of a building) must exist inside the caller's business."""
    if parent_id is not None and not parent_service.exists_in_scope(parent_id):
        raise NotFound(f"The {label} was not found.")
