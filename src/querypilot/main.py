from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.exceptions import HTTPException

from .admin_api import admin_router
from .config import settings
from .query_plan import chat_router, query_router

app = FastAPI(title="QueryPilot")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings().allowed_origins.split(",")],
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(HTTPException)
async def error(request: Request, exc: HTTPException):
    codes = {
        401: "UNAUTHENTICATED",
        403: "ACCESS_DENIED",
        404: "NOT_FOUND",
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


def current_user(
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
    try:
        response = httpx.get(
            cfg.supabase_url.rstrip("/") + "/auth/v1/user",
            headers={
                "apikey": key,
                "Authorization": "Bearer " + token.credentials,
            },
            timeout=5,
        )
        if response.status_code in (401, 403):
            raise HTTPException(401, "Phiên không hợp lệ.")
        response.raise_for_status()
        user = response.json()
        role = user.get("app_metadata", {}).get("role")
        if role not in ("analyst", "admin"):
            raise HTTPException(403, "Tài khoản chưa được cấp quyền.")
        return {"id": user["id"], "email": user["email"], "role": role}
    except (httpx.HTTPError, ValueError, KeyError, AttributeError) as exc:
        raise HTTPException(503, "Dịch vụ xác thực chưa sẵn sàng.") from exc


@app.get("/api/v1/healthz")
def health():
    return {"status": "ok"}


@app.get("/api/v1/auth/me")
def me(user: Annotated[dict, Depends(current_user)]):
    return user


app.include_router(query_router(current_user))
app.include_router(admin_router(current_user))
app.include_router(chat_router(current_user))
