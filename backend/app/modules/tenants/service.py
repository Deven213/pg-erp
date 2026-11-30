"""Businesses (tenants). Owners see and edit only their own business; creating and deleting
businesses is a platform (super admin) action."""

from app.common.crud import ResourceSpec
from app.core.exceptions import Forbidden
from app.modules.properties.models import Property
from app.modules.tenants.models import Tenant
from app.modules.tenants.schemas import TenantOut, TenantUpsert
from app.modules.users.models import User


def scope(stmt, principal):
    if principal.is_super_admin:
        return stmt
    return stmt.where(Tenant.id == principal.tenant_id) if principal.tenant_id else stmt.where(False)


def guard(db, principal, data, existing):
    if existing is None and not principal.is_super_admin:
        raise Forbidden("Only platform administrators can create a business.")
    if "status" in data and not principal.is_super_admin and existing is not None and data["status"] != existing.status:
        raise Forbidden("Only platform administrators can change a business's status.")


SPEC: ResourceSpec[Tenant] = ResourceSpec(
    model=Tenant,
    upsert_schema=TenantUpsert,
    out_schema=TenantOut,
    singular="Business",
    plural="Businesses",
    scope=scope,
    guard=guard,
    children=[(Property.tenant_id, "properties"), (User.tenant_id, "users")],
    order_by=[Tenant.business_name],
)
