import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, model_validator

from app.services.auth import AuthError

router = APIRouter(prefix="/auth", tags=["authentication"])
_attempts: dict[str, deque[float]] = defaultdict(deque)


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=80, pattern=r"^[A-Za-z0-9_.@-]+$")
    password: str = Field(min_length=8, max_length=128)
    remember_me: bool = False


class Registration(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    username: str = Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9_.-]+$")
    email: str = Field(min_length=5, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def passwords_match(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self


class SetupRequest(Credentials):
    role: str = Field(default="Admin", pattern="^(Admin|Operator|Viewer)$")
    setup_token: str = Field(min_length=16, max_length=256)


def _service(request: Request):
    return request.app.state.auth


def _limited(request: Request):
    key = request.client.host if request.client else "unknown"
    now = time.monotonic()
    bucket = _attempts[key]
    while bucket and bucket[0] < now - 60:
        bucket.popleft()
    if len(bucket) >= 10:
        raise HTTPException(429, "Too many authentication attempts")
    bucket.append(now)


def current_user(request: Request):
    token = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
    token = token or request.cookies.get("opspilot_access")
    if not token:
        raise HTTPException(401, "Authentication required")
    try:
        claims = _service(request).decode(token)
        if claims.get("type") != "access":
            raise AuthError("Invalid token")
        return _service(request).user(claims["sub"])
    except AuthError:
        raise HTTPException(401, "Authentication required") from None


def require_roles(*roles):
    def dependency(user=Depends(current_user)):
        if user["role"] not in roles:
            raise HTTPException(403, "Insufficient permissions")
        return user
    return dependency


def _cookies(response: Response, access: str, refresh: str, remember_me: bool = False):
    response.set_cookie("opspilot_access", access, httponly=True, secure=False, samesite="lax", max_age=900 if remember_me else None)
    response.set_cookie("opspilot_refresh", refresh, httponly=True, secure=False, samesite="lax", max_age=604800 if remember_me else None)


@router.post("/setup", status_code=201)
def setup(body: SetupRequest, request: Request):
    _limited(request)
    try:
        return {"user": _service(request).setup(body.username, body.password, body.role, body.setup_token)}
    except (AuthError, ValueError):
        raise HTTPException(403, "Initial admin setup is unavailable") from None


@router.post("/register", status_code=201)
def register(body: Registration, request: Request):
    _limited(request)
    try:
        user = _service(request).register(body.full_name, body.username, body.email, body.password)
    except AuthError as exc:
        raise HTTPException(409, str(exc)) from None
    return {"user": user}


@router.post("/login")
def login(body: Credentials, request: Request, response: Response):
    _limited(request)
    try:
        user, access, refresh = _service(request).login(body.username, body.password)
    except AuthError:
        raise HTTPException(401, "Invalid credentials") from None
    _cookies(response, access, refresh, body.remember_me)
    return {"user": user, "access_token": access, "token_type": "bearer", "expires_in": 900}


@router.post("/refresh")
def refresh(request: Request, response: Response):
    _limited(request)
    try:
        user, access, refresh_token = _service(request).refresh(request.cookies.get("opspilot_refresh", ""))
    except AuthError:
        raise HTTPException(401, "Refresh token is invalid or expired") from None
    _cookies(response, access, refresh_token)
    return {"user": user, "access_token": access, "token_type": "bearer", "expires_in": 900}


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, user=Depends(current_user)):
    _service(request).logout(request.cookies.get("opspilot_refresh"), user["id"])
    response.delete_cookie("opspilot_access")
    response.delete_cookie("opspilot_refresh")


@router.get("/me")
def me(user=Depends(current_user)):
    return {"user": user}
