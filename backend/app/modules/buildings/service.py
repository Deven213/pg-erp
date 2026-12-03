"""Buildings belong to a property; isolation follows building → property → business."""

from app.common.crud import CrudService, ResourceSpec
from app.common.scoping import require_parent, restrict
from app.modules.buildings.models import Building
from app.modules.buildings.schemas import BuildingOut, BuildingUpsert
from app.modules.floors.models import Floor
from app.modules.properties import service as properties
from app.modules.properties.models import Property


def scope(stmt, principal):
    stmt = stmt.join(Property, Building.property_id == Property.id).where(Property.is_deleted.is_(False))
    return restrict(stmt, principal, Property.tenant_id)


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
    children=[(Floor.building_id, "floors")],
    order_by=[Building.building_name],
    filters={"property_id": (Building.property_id, "property")},
)
