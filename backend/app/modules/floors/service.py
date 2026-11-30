"""Floors belong to a building; isolation follows floor → building → property → business."""

from app.common.crud import CrudService, ResourceSpec
from app.common.scoping import require_parent, restrict
from app.modules.buildings import service as buildings
from app.modules.buildings.models import Building
from app.modules.floors.models import Floor
from app.modules.floors.schemas import FloorOut, FloorUpsert
from app.modules.properties.models import Property


def scope(stmt, principal):
    stmt = stmt.join(Building, Floor.building_id == Building.id).join(Property, Building.property_id == Property.id)
    return restrict(stmt, principal, Property.tenant_id)


def guard(db, principal, data, existing):
    require_parent(CrudService(buildings.SPEC, db, principal), data.get("building_id"), "building")


SPEC: ResourceSpec[Floor] = ResourceSpec(
    model=Floor,
    upsert_schema=FloorUpsert,
    out_schema=FloorOut,
    singular="Floor",
    plural="Floors",
    scope=scope,
    guard=guard,
    order_by=[Floor.floor_number],
)
