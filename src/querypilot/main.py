import hashlib
import threading
import time
from collections import OrderedDict
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, StrictStr, StringConstraints
from starlette.exceptions import HTTPException

from .admin_api import admin_router
from .alerts import alerts_router
from .config import settings
from .query_plan import chat_router, query_router

app = FastAPI(title="QueryPilot")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings().allowed_origins.split(",")],
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["Retry-After"],
)


@app.exception_handler(HTTPException)
async def error(request: Request, exc: HTTPException):
    codes = {
        401: "UNAUTHENTICATED",
        403: "ACCESS_DENIED",
        404: "NOT_FOUND",
        409: "REVIEW_CONFLICT",
        422: "INVALID_REQUEST",
        500: "INTERNAL_ERROR",
        503: "SERVICE_UNAVAILABLE",
    }
    return JSONResponse(
        {
            "error": {
                "code": codes.get(exc.status_code, "HTTP_ERROR"),
                "message": str(exc.detail),
            }
        },
        status_code=exc.status_code,
    )


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    return JSONResponse(
        {
            "error": {
                "code": "INVALID_REQUEST",
                "message": "Dữ liệu gửi lên không hợp lệ.",
            }
        },
        status_code=422,
    )


AUTH_CACHE_TTL = 60.0
# Thao tác quản trị luôn hỏi lại Supabase Auth, không dùng cache 60 giây: Admin bị hạ quyền hoặc
# bị khóa thì mất quyền ngay ở lượt gọi kế tiếp (review 11/12 P2).
ADMIN_PATH_PREFIXES = ("/api/v1/admin/", "/api/v1/logs")
ADMIN_PATH_SUFFIXES = ("/revise",)
AUTH_CACHE_MAX = 1024
AUTH_RETRY_DELAY = 0.25
_auth_cache: OrderedDict[str, tuple[float, dict]] = OrderedDict()
_auth_cache_lock = threading.Lock()
_auth_client: httpx.Client | None = None
_auth_client_lock = threading.Lock()


@dataclass
class _AuthCacheFence:
    active: int = 0
    generation: int = 0
    profile_writes: int = 0


# Metadata only for tokens with active auth calls; removed when the last call exits.
_auth_inflight: dict[str, _AuthCacheFence] = {}


def _auth_http() -> httpx.Client:
    global _auth_client
    with _auth_client_lock:
        if _auth_client is None:
            _auth_client = httpx.Client(
                timeout=httpx.Timeout(10.0, connect=5.0),
                limits=httpx.Limits(max_keepalive_connections=20, max_connections=50),
            )
        return _auth_client


def _reset_auth_cache() -> None:
    with _auth_cache_lock:
        _auth_cache.clear()
        for fence in _auth_inflight.values():
            fence.generation += 1


def _cache_key(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _cache_get(key: str) -> dict | None:
    now = time.monotonic()
    with _auth_cache_lock:
        entry = _auth_cache.get(key)
        if entry is None:
            return None
        if entry[0] <= now:
            del _auth_cache[key]
            return None
        return dict(entry[1])


@contextmanager
def _cache_fence(key: str, *, profile_write: bool = False) -> Iterator[int | None]:
    with _auth_cache_lock:
        fence = _auth_inflight.setdefault(key, _AuthCacheFence())
        fence.active += 1
        if profile_write:
            fence.profile_writes += 1
            _auth_cache.pop(key, None)
        generation = None
        if profile_write or not fence.profile_writes:
            fence.generation += 1
            generation = fence.generation
    try:
        yield generation
    finally:
        with _auth_cache_lock:
            if profile_write:
                fence.profile_writes -= 1
                fence.generation += 1
            fence.active -= 1
            if not fence.active:
                del _auth_inflight[key]


def _cache_drop(key: str) -> None:
    with _auth_cache_lock:
        _auth_cache.pop(key, None)
        if (fence := _auth_inflight.get(key)) is not None:
            fence.generation += 1


def _cache_put(
    key: str, user: dict, generation: int | None, *, profile_write: bool = False
) -> None:
    now = time.monotonic()
    with _auth_cache_lock:
        fence = _auth_inflight.get(key)
        if (
            fence is None
            or fence.generation != generation
            or fence.profile_writes != int(profile_write)
        ):
            return
        _auth_cache[key] = (now + AUTH_CACHE_TTL, dict(user))
        _auth_cache.move_to_end(key)
        while len(_auth_cache) > AUTH_CACHE_MAX:
            expired = next(
                (k for k, (exp_at, _) in _auth_cache.items() if exp_at <= now), None
            )
            _auth_cache.pop(expired if expired is not None else next(iter(_auth_cache)))


def _fetch_auth_user(url: str, headers: dict[str, str]) -> httpx.Response:
    """GET Supabase Auth, retrying once on transport errors and 5xx."""
    for attempt in range(2):
        try:
            response = _auth_http().get(url, headers=headers)
        except httpx.TransportError:
            if attempt:
                raise
        else:
            if response.status_code < 500 or attempt:
                return response
        time.sleep(AUTH_RETRY_DELAY)
    raise AssertionError("unreachable")


def _needs_fresh_auth(request: Request | None) -> bool:
    if request is None:
        return False
    path = request.url.path
    return (
        path.startswith(ADMIN_PATH_PREFIXES)
        or path.endswith(ADMIN_PATH_SUFFIXES)
        or (path == "/api/v1/auth/me" and request.method == "PATCH")
    )


def _extract_display_name(user: dict) -> str | None:
    meta = user.get("user_metadata")
    if not isinstance(meta, dict):
        return None
    for field in ("full_name", "display_name", "name"):
        raw = meta.get(field)
        if isinstance(raw, str):
            cleaned = raw.strip()
            if cleaned:
                return cleaned[:80]
    return None


def _auth_identity(user: dict) -> dict:
    role = (user.get("app_metadata") or {}).get("role")
    if role not in ("analyst", "admin"):
        raise HTTPException(403, "Tài khoản chưa được cấp quyền.")
    return {
        "id": user["id"],
        "email": user["email"],
        "role": role,
        "display_name": _extract_display_name(user),
    }


class ProfilePatchBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: Annotated[
        StrictStr, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
    ]


def current_user(
    request: Request,
    token: Annotated[
        HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
    ],
):
    if token is None:
        raise HTTPException(401, "Cần đăng nhập.")
    cfg = settings()
    key = cfg.supabase_anon_key.get_secret_value()
    if not cfg.supabase_url or not key:
        raise HTTPException(503, "Chưa cấu hình Supabase Auth.")
    cache_key = _cache_key(token.credentials)
    cached = _cache_get(cache_key)
    if cached is not None and not _needs_fresh_auth(request):
        return cached
    with _cache_fence(cache_key) as generation:
        try:
            response = _fetch_auth_user(
                cfg.supabase_url.rstrip("/") + "/auth/v1/user",
                {"apikey": key, "Authorization": "Bearer " + token.credentials},
            )
            if response.status_code in (401, 403):
                raise HTTPException(401, "Phiên không hợp lệ.")
            response.raise_for_status()
            result = _auth_identity(response.json())
        except HTTPException:
            _cache_drop(cache_key)
            raise
        except (httpx.HTTPError, ValueError, KeyError, AttributeError) as exc:
            raise HTTPException(503, "Dịch vụ xác thực chưa sẵn sàng.") from exc
        _cache_put(cache_key, result, generation)
        return dict(result)


@app.get("/api/v1/healthz")
def health():
    return {"status": "ok"}


@app.get("/api/v1/auth/me")
def me(user: Annotated[dict, Depends(current_user)]):
    return user


@app.patch("/api/v1/auth/me")
def update_me(
    body: ProfilePatchBody,
    user: Annotated[dict, Depends(current_user)],
    token: Annotated[
        HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
    ],
):
    if token is None:
        raise HTTPException(401, "Cần đăng nhập.")
    cfg = settings()
    key = cfg.supabase_anon_key.get_secret_value()
    if not cfg.supabase_url or not key:
        raise HTTPException(503, "Chưa cấu hình Supabase Auth.")
    cache_key = _cache_key(token.credentials)
    with _cache_fence(cache_key, profile_write=True) as generation:
        try:
            response = _auth_http().put(
                cfg.supabase_url.rstrip("/") + "/auth/v1/user",
                headers={"apikey": key, "Authorization": "Bearer " + token.credentials},
                json={"data": {"full_name": body.display_name}},
            )
            if response.status_code in (401, 403):
                raise HTTPException(401, "Phiên không hợp lệ.")
            response.raise_for_status()
            result = _auth_identity(response.json())
            if result["id"] != user["id"]:
                raise ValueError("Unexpected profile identity")
            result["display_name"] = result["display_name"] or body.display_name
        except HTTPException:
            _cache_drop(cache_key)
            raise
        except (httpx.HTTPError, ValueError, KeyError, AttributeError) as exc:
            _cache_drop(cache_key)
            raise HTTPException(503, "Chưa thể cập nhật tên hiển thị.") from exc

        _cache_put(cache_key, result, generation, profile_write=True)
        return result


app.include_router(query_router(current_user))
app.include_router(admin_router(current_user))
app.include_router(chat_router(current_user))
app.include_router(alerts_router(current_user))
