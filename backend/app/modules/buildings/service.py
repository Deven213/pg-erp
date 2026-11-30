"""Buildings belong to a property; isolation follows building → property → business."""

from app.common.crud import CrudService, ResourceSpec
from app.common.scoping import require_parent, restrict
from app.modules.buildings.models import Building
from app.modules.buildings.schemas import BuildingOut, BuildingUpsert
from app.modules.properties import service as properties
from app.modules.properties.models import Property


def scope(stmt, principal):
    return restrict(stmt.join(Property, Building.property_id == Property.id), principal, Property.tenant_id)


def guard(db, principal, data, existing):
    require_parent(CrudService(properties.SPEC, db, principal), data.get("property_id"), "property")


SPEC: ResourceSpec[Building] = ResourceSpec(
    model=Building,
    upsert_schema=BuildingUpsert,
    out_schema=BuildingOut,
    singular="Building",
    plural="Buildings",
    scope=scope,
    guard=guard,
    order_by=[Building.building_name],
)
