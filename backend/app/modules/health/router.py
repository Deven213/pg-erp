import logging

from fastapi import APIRouter

from app.core.database import ping_database
from app.core.responses import ApiResponse, error_response, ok

router = APIRouter(tags=["Health"])
log = logging.getLogger("pg_erp")


@router.get("/health", response_model=ApiResponse[None], summary="Health")
def health():
    """Unchanged contract: the web process is running."""
    return ok("Service is healthy.", None)


@router.get("/health/database", response_model=ApiResponse[dict], summary="Database health (new, additive)")
def database_health():
    """New: also checks the database answers `SELECT 1`. Never returns connection details."""
    try:
        ping_database()
    except Exception as exc:  # report a clean 503, log the type only
        log.warning("database health check failed: %s", type(exc).__name__)
        return error_response(
            503, "Database unavailable.", "The database could not be reached.", {"database": "unavailable"}
        )
    return ok("Database is reachable.", {"database": "ok"})
