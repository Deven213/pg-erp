from fastapi import APIRouter, Request

from app.api.deps import CurrentPrincipal, DbSession
from app.core.exceptions import AuthFailed
from app.core.permissions import normalise_role
from app.core.responses import ApiResponse, ok
from app.modules.auth.schemas import LoginRequest, RefreshRequest, SessionUser, TokenData
from app.modules.auth.service import AuthService
from app.modules.users.repository import UserRepository

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=ApiResponse[TokenData], summary="Login")
def login(body: LoginRequest, db: DbSession, request: Request):
    service = AuthService(db, request.headers.get("User-Agent"))
    return ok("Login successful.", service.login(body.email, body.password))


@router.post("/refresh", response_model=ApiResponse[TokenData], summary="Refresh")
def refresh(body: RefreshRequest, db: DbSession, request: Request):
    service = AuthService(db, request.headers.get("User-Agent"))
    return ok("Token refreshed successfully.", service.refresh(body.refresh_token))


@router.post("/logout", response_model=ApiResponse[None], summary="Logout")
def logout(body: RefreshRequest, db: DbSession):
    AuthService(db).logout(body.refresh_token)
    return ok("Logout successful.", None)


@router.get("/me", response_model=ApiResponse[SessionUser], summary="Current user (new, additive)")
def me(principal: CurrentPrincipal, db: DbSession):
    """New endpoint (not in v0.1.0): lets the app read its role and business without decoding the JWT."""
    repo = UserRepository(db)
    user = repo.get_active(principal.user_id)
    if user is None:
        raise AuthFailed()
    roles = [normalise_role(r) for r in repo.role_names(user.id)]
    return ok(
        "Current user fetched successfully.",
        SessionUser(id=user.id, full_name=user.full_name, email=user.email, tenant_id=user.tenant_id, roles=roles),
    )
