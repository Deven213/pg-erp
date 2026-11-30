"""Application errors and handlers. Messages for 401/422 match the live PG ERP API word for word,
because the mobile app already shows them. Internal details are never returned to the client."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.responses import error_response

log = logging.getLogger("pg_erp")


class AppError(Exception):
    status_code = 400
    message = "Request failed."
    error_message = "The request could not be completed."
    data: object = None

    def __init__(self, error_message: str | None = None, *, message: str | None = None, data: object = None):
        super().__init__(error_message or self.error_message)
        if error_message:
            self.error_message = error_message
        if message:
            self.message = message
        if data is not None:
            self.data = data


class AuthRequired(AppError):
    status_code = 401
    message = "Authentication required."
    error_message = "A valid Bearer access token is required."
    data: object = []


class AuthFailed(AppError):
    status_code = 401
    message = "Authentication failed."
    error_message = "The access token is invalid or expired."
    data: object = []


class LoginFailed(AppError):
    status_code = 401
    message = "Login failed."
    error_message = "Email or password is incorrect, or the account is inactive."


class RefreshFailed(AppError):
    status_code = 401
    message = "Token refresh failed."
    error_message = "Refresh token is invalid, expired, or revoked."


class LogoutFailed(AppError):
    status_code = 401
    message = "Logout failed."
    error_message = "Refresh token is invalid or already revoked."


class Forbidden(AppError):
    status_code = 403
    message = "Access denied."
    error_message = "You do not have permission to perform this action."


class NotFound(AppError):
    status_code = 404
    message = "Not found."
    error_message = "The requested record was not found."


class Invalid(AppError):
    """A business-rule validation failure the schema can't express (same envelope as request validation)."""

    status_code = 422
    message = "Request validation failed."
    error_message = "Please check the request data and try again."


class Conflict(AppError):
    status_code = 409
    message = "Conflict."
    error_message = "The record conflicts with existing data."


def install_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return error_response(exc.status_code, exc.message, exc.error_message, exc.data)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        log.info("validation failed: %s", [e.get("loc") for e in exc.errors()])
        return error_response(422, "Request validation failed.", "Please check the request data and try again.")

    @app.exception_handler(IntegrityError)
    async def _integrity(_: Request, exc: IntegrityError):
        # Unique / foreign-key violations: a clear message, never the SQL.
        log.info("integrity error: %s", type(exc.orig).__name__)
        return error_response(409, "Conflict.", "The record conflicts with existing data or is still in use.")

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            return error_response(404, "Not found.", "The requested resource was not found.")
        if exc.status_code == 405:
            return error_response(405, "Method not allowed.", "This method is not supported for this endpoint.")
        return error_response(exc.status_code, "Request failed.", "The request could not be completed.")

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception):
        log.exception("unhandled error", exc_info=exc)
        return error_response(500, "Server error.", "Something went wrong on our side. Please try again.")
