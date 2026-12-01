"""Shared identity rules. Client-supplied guest names never grant authority."""
from dataclasses import dataclass
from datetime import datetime

from fastapi import HTTPException, Request
import jwt
from app.config import CORS_ORIGINS, JWT_SECRET_KEY, SESSION_COOKIE

ALGORITHM = "HS256"


@dataclass(frozen=True)
class Principal:
    username: str
    kind: str
    token_id: str
    expires_at: datetime
    role: str = "guest"


def principal_from_token(token: str) -> Principal:
    from app.database import SessionLocal
    from app.routers.auth import RevokedToken, User
    try:
        claims = jwt.decode(token, JWT_SECRET_KEY, algorithms=[ALGORITHM],
                            options={"require": ["exp", "sub", "jti", "kind"]})
        subject, kind = claims["sub"], claims["kind"]
        if not isinstance(subject, str) or kind not in {"user", "guest"}:
            raise jwt.InvalidTokenError()
        with SessionLocal() as db:
            if db.get(RevokedToken, claims["jti"]):
                raise jwt.InvalidTokenError()
            role = "guest"
            if kind == "user":
                user = db.query(User).filter(User.username == subject).first()
                if not user or user.status != "active" or claims.get("version") != (user.token_version or 0):
                    raise jwt.InvalidTokenError()
                role = user.role
            elif not subject.startswith("guest:"):
                raise jwt.InvalidTokenError()
        return Principal(subject, kind, claims["jti"], datetime.utcfromtimestamp(claims["exp"]), role)
    except (jwt.InvalidTokenError, ValueError, TypeError, KeyError):
        raise HTTPException(401, "登录已失效，请重新登录", headers={"WWW-Authenticate": "Bearer"}) from None


def get_principal(request: Request) -> Principal:
    auth = request.headers.get("authorization", "")
    if auth:
        scheme, _, token = auth.partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            raise HTTPException(401, "登录凭证不合法")
    else:
        token = request.cookies.get(SESSION_COOKIE, "")
        origin = request.headers.get("origin")
        if request.method not in {"GET", "HEAD", "OPTIONS"} and origin:
            own = f"{request.url.scheme}://{request.url.netloc}"
            if origin not in CORS_ORIGINS and origin != own:
                raise HTTPException(403, "请求来源不受信任")
    if not token:
        raise HTTPException(401, "请先登录或创建游客会话")
    principal = principal_from_token(token.strip())
    cookie = request.cookies.get(SESSION_COOKIE, '')
    if auth and cookie:
        try:
            cookie_principal = principal_from_token(cookie)
        except HTTPException:
            cookie_principal = None
        if cookie_principal and principal.username != cookie_principal.username:
            raise HTTPException(409, '其他标签页已切换账号，请重新登录以统一浏览器身份')
    return principal


def request_username(request: Request) -> str:
    return get_principal(request).username


def registered_username(request: Request) -> str:
    principal = get_principal(request)
    if principal.kind != "user":
        raise HTTPException(403, "此功能需要注册账号")
    return principal.username
