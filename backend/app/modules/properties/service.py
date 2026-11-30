"""Property business rules: a property always belongs to the caller's business."""

from app.common.crud import ResourceSpec
from app.common.scoping import check_tenant_write, restrict
from app.modules.buildings.models import Building
from app.modules.properties.models import Property
from app.modules.properties.schemas import PropertyOut, PropertyUpsert

SPEC: ResourceSpec[Property] = ResourceSpec(
    model=Property,
    upsert_schema=PropertyUpsert,
    out_schema=PropertyOut,
    singular="Property",
    plural="Properties",
    scope=lambda stmt, p: restrict(stmt, p, Property.tenant_id),
    guard=check_tenant_write,
    children=[(Building.property_id, "buildings")],
    order_by=[Property.property_name],
)
