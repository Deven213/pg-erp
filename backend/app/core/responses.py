"""The response envelope used by every endpoint, matching the existing PG ERP API:

{ "success": bool, "message": str, "errorMessage": str | null, "data": any }
"""

from typing import Any, Generic, TypeVar

from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """Typed envelope, so Swagger documents the shape of `data` (the old API typed it as `any`)."""

    model_config = ConfigDict(populate_by_name=True)

    success: bool = True
    message: str
    error_message: str | None = Field(default=None, alias="errorMessage")
    data: T | None = None


def ok(message: str, data: Any = None) -> ApiResponse[Any]:
    return ApiResponse[Any](message=message, data=data)


def error_response(status_code: int, message: str, error_message: str, data: Any = None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"success": False, "message": message, "errorMessage": error_message, "data": data},
    )
