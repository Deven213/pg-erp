"""Generic, tenant-aware CRUD used by the resource modules.

Every resource in the PG ERP API follows one pattern (OpenAPI v0.1.0):
    GET    /resource          list (scoped to the caller's business, soft-deleted rows hidden)
    GET    /resource?id=uuid  one record
    GET    /resource?<parent>_id=uuid  only records under that parent (contract v0.2, optional, additive)
    POST   /resource          create (no id) or update (with id) — fields not sent are left unchanged
    DELETE /resource/{param}  soft delete (is_deleted = true); refused while active child records exist

A module supplies a ResourceSpec (model, schemas, scope, guards); this file supplies the service and router.
Business rules stay in each module's service.py; queries stay here and in module repositories.
"""

import inspect
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.api.deps import DbSession
from app.common.models import Base
from app.core.exceptions import Conflict, NotFound
from app.core.permissions import Principal
from app.core.responses import ApiResponse, ok

M = TypeVar("M", bound=Base)

ScopeFn = Callable[[Select, Principal], Select]
GuardFn = Callable[[Session, Principal, dict[str, Any], Any], None]
PrepareFn = Callable[[dict[str, Any], Any], dict[str, Any]]
DeleteGuardFn = Callable[[Session, Principal, Any], None]


@dataclass
class ResourceSpec(Generic[M]):
    model: type[M]
    upsert_schema: type[BaseModel]
    out_schema: type[BaseModel]
    singular: str
    plural: str
    #: Adds the tenant restriction to a SELECT. None → platform-wide resource (no tenant).
    scope: ScopeFn | None = None
    #: Validates a create/update before it is written (parents, tenant, uniqueness). Raises AppError.
    guard: GuardFn | None = None
    #: Transforms the incoming data before writing (e.g. hash a password).
    prepare: PrepareFn | None = None
    #: Runs before a soft delete (extra checks or side effects such as revoking sessions). Raises AppError.
    delete_guard: DeleteGuardFn | None = None
    #: Active child records that block a delete: (child foreign-key column, plural label),
    #: e.g. (Building.property_id, "buildings").
    children: list[tuple[Any, str]] = field(default_factory=list)
    order_by: list[Any] = field(default_factory=list)
    #: Optional parent filters for GET lists (contract v0.2): query parameter name → (column, label).
    #: The column must be reachable from the statement built by `scope` (e.g. a joined parent table).
    filters: dict[str, tuple[Any, str]] = field(default_factory=dict)


class CrudService(Generic[M]):
    def __init__(self, spec: ResourceSpec[M], db: Session, principal: Principal):
        self.spec, self.db, self.principal = spec, db, principal

    def _select(self) -> Select:
        model = self.spec.model
        stmt = select(model).where(model.is_deleted.is_(False))  # type: ignore[attr-defined]
        if self.spec.scope is not None:
            stmt = self.spec.scope(stmt, self.principal)
        return stmt

    def list(self, filters: dict[str, uuid.UUID] | None = None) -> list[M]:
        order = self.spec.order_by or [self.spec.model.id]  # type: ignore[attr-defined]
        stmt = self._select()
        for name, value in (filters or {}).items():
            stmt = stmt.where(self.spec.filters[name][0] == value)
        return list(self.db.scalars(stmt.order_by(*order)).unique().all())

    def get(self, record_id: uuid.UUID) -> M:
        """Returns the record only if it is inside the caller's scope (otherwise 404, never 403,
        so other businesses' ids can't be probed)."""
        obj = self.db.scalars(self._select().where(self.spec.model.id == record_id)).first()  # type: ignore[attr-defined]
        if obj is None:
            raise NotFound()
        return obj

    def exists_in_scope(self, record_id: uuid.UUID) -> bool:
        stmt = self._select().where(self.spec.model.id == record_id)  # type: ignore[attr-defined]
        return self.db.scalars(stmt).first() is not None

    def save(self, payload: BaseModel) -> M:
        data = payload.model_dump(exclude_unset=True)
        record_id = data.pop("id", None)
        existing = self.get(record_id) if record_id else None
        if self.spec.guard:
            self.spec.guard(self.db, self.principal, data, existing)
        if self.spec.prepare:
            data = self.spec.prepare(data, existing)
        if existing is not None:
            for key, value in data.items():
                setattr(existing, key, value)
            obj = existing
        else:
            obj = self.spec.model(**data)
            self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def delete(self, record_id: uuid.UUID) -> None:
        """Soft delete: the row stays in the database with is_deleted = true (history is kept)."""
        obj = self.get(record_id)
        for fk_column, label in self.spec.children:
            child = fk_column.class_
            active = select(child.id).where(fk_column == obj.id, child.is_deleted.is_(False)).limit(1)
            if self.db.scalars(active).first() is not None:
                raise Conflict(f"Remove its {label} first.", message="Record still in use.")
        if self.spec.delete_guard:
            self.spec.delete_guard(self.db, self.principal, obj)
        obj.is_deleted = True  # type: ignore[attr-defined]
        self.db.commit()


def build_crud_router(
    spec: ResourceSpec,
    *,
    prefix: str,
    tag: str,
    path_param: str,
    read_dep: Callable[..., Principal],
    write_dep: Callable[..., Principal],
    delete_dep: Callable[..., Principal],
) -> APIRouter:
    """Creates the three routes with the exact paths, methods and parameter names of the existing API."""
    router = APIRouter(prefix=prefix, tags=[tag])
    Out = spec.out_schema
    Body = spec.upsert_schema

    def to_out(obj: Any) -> BaseModel:
        return Out.model_validate(obj)

    def list_or_get(**kwargs):
        service = CrudService(spec, kwargs["db"], kwargs["principal"])
        if kwargs["id"] is not None:
            return ok(f"{spec.singular} fetched successfully.", to_out(service.get(kwargs["id"])))
        filters = {name: kwargs[name] for name in spec.filters if kwargs.get(name) is not None}
        return ok(f"{spec.plural} fetched successfully.", [to_out(o) for o in service.list(filters)])

    # `id` is the v0.1.0 parameter; parent filters are optional v0.2 additions (unknown values → empty list).
    kw = inspect.Parameter.KEYWORD_ONLY
    list_or_get.__signature__ = inspect.Signature(  # type: ignore[attr-defined]
        [
            inspect.Parameter("db", kw, annotation=DbSession),
            inspect.Parameter("principal", kw, annotation=Principal, default=Depends(read_dep)),
            inspect.Parameter(
                "id",
                kw,
                annotation=uuid.UUID | None,
                default=Query(default=None, description="Return only this record"),
            ),
            *(
                inspect.Parameter(
                    name,
                    kw,
                    annotation=uuid.UUID | None,
                    default=Query(default=None, description=f"Only {spec.plural.lower()} in this {label}"),
                )
                for name, (_column, label) in spec.filters.items()
            ),
        ]
    )
    router.add_api_route(
        "",
        list_or_get,
        methods=["GET"],
        response_model=ApiResponse[list[Out] | Out],  # type: ignore[valid-type]
        summary=f"List {spec.plural.lower()} (or one with ?id=)",
    )

    def save(body, db: DbSession, principal: Principal = Depends(write_dep)):
        service = CrudService(spec, db, principal)
        is_update = getattr(body, "id", None) is not None
        obj = service.save(body)
        return ok(f"{spec.singular} {'updated' if is_update else 'created'} successfully.", to_out(obj))

    save.__annotations__["body"] = Body
    router.add_api_route(
        "",
        save,
        methods=["POST"],
        response_model=ApiResponse[Out],
        summary=f"Create or update a {spec.singular.lower()}",  # type: ignore[valid-type]
    )

    def delete(**kwargs):
        CrudService(spec, kwargs["db"], kwargs["principal"]).delete(kwargs[path_param])
        return ok(f"{spec.singular} deleted successfully.", None)

    # The existing API names the path parameter per resource (record_id, tenant_id, user_id …),
    # so the signature is built explicitly with that name.
    delete.__signature__ = inspect.Signature(  # type: ignore[attr-defined]
        [
            inspect.Parameter(path_param, kw, annotation=uuid.UUID, default=Path(...)),
            inspect.Parameter("db", kw, annotation=DbSession),
            inspect.Parameter("principal", kw, annotation=Principal, default=Depends(delete_dep)),
        ]
    )
    router.add_api_route(
        f"/{{{path_param}}}",
        delete,
        methods=["DELETE"],
        response_model=ApiResponse[None],
        summary=f"Delete a {spec.singular.lower()}",
    )
    return router
