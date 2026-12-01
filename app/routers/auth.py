"""Authentication router for user login, register and token management."""

from datetime import datetime, timedelta
from typing import Optional
import base64
import hmac
import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.orm import Session
import hashlib
import jwt

from app.database import SessionLocal
from app.models.base import Base
from app.config import JWT_SECRET_KEY, SESSION_COOKIE, COOKIE_SECURE
from app.security import registered_username, get_principal

# JWT settings - 从环境变量读取，避免硬编码
SECRET_KEY = JWT_SECRET_KEY
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS = 7

router = APIRouter(prefix="/auth", tags=["authentication"])
security = HTTPBearer()


class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=True)
    nickname = Column(String, nullable=True)
    avatar = Column(String, nullable=True)
    role = Column(String, default="student")  # student, teacher, admin
    status = Column(String, default="active")  # active, inactive, banned
    created_at = Column(DateTime, default=datetime.utcnow)
    last_login = Column(DateTime, nullable=True)
    login_count = Column(Integer, default=0)
    token_version = Column(Integer, default=0)


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"
    token_id = Column(String, primary_key=True)
    expires_at = Column(DateTime, nullable=False)


# Pydantic models
class UserCreate(BaseModel):
    username: str
    password: str
    email: Optional[str] = None
    nickname: Optional[str] = None


class UserLogin(BaseModel):
    username: str
    password: str


class UserUpdate(BaseModel):
    nickname: Optional[str] = None
    email: Optional[str] = None
    avatar: Optional[str] = None


class TokenResponse(BaseModel):
    code: int
    message: str
    data: Optional[dict] = None


class UserResponse(BaseModel):
    id: int
    username: str
    nickname: Optional[str] = None
    email: Optional[str] = None
    avatar: Optional[str] = None
    role: str = "student"
    created_at: Optional[datetime] = None
    last_login: Optional[datetime] = None


# Helper functions
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000)
    return "pbkdf2_sha256$600000$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hash."""
    if hashed_password.startswith("pbkdf2_sha256$"):
        try:
            _, rounds, salt, expected = hashed_password.split("$")
            digest = hashlib.pbkdf2_hmac("sha256", plain_password.encode(), base64.b64decode(salt), int(rounds))
            return hmac.compare_digest(base64.b64encode(digest).decode(), expected)
        except (ValueError, TypeError):
            return False
    return hmac.compare_digest(hashlib.sha256(plain_password.encode()).hexdigest(), hashed_password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Create JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "iat": datetime.utcnow(), "jti": uuid.uuid4().hex})
    to_encode.setdefault("kind", "user")
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def verify_token(request: Request):
    return registered_username(request)


def _set_session(response: Response, token: str, max_age: int = 86400):
    response.set_cookie(SESSION_COOKIE, token, httponly=True, secure=COOKIE_SECURE,
                        samesite="lax", max_age=max_age, path="/")


@router.post("/guest", response_model=TokenResponse)
def create_guest(response: Response):
    token = create_access_token({"sub": f"guest:{uuid.uuid4().hex}", "kind": "guest"}, timedelta(hours=12))
    _set_session(response, token, 43200)
    return TokenResponse(code=0, message="游客会话已创建", data={"token": token, "user": {"username": "游客", "role": "guest"}})


# API endpoints
@router.post("/register", response_model=TokenResponse)
def register(user: UserCreate, db: Session = Depends(get_db)):
    """Register a new user."""
    user.username = user.username.strip()
    user.email = (user.email or '').strip() or None
    # Check if user already exists
    db_user = db.query(User).filter(User.username == user.username).first()
    if db_user:
        return TokenResponse(
            code=1,
            message="用户名已存在"
        )
    
    # Check if email already exists
    if user.email:
        db_email = db.query(User).filter(User.email == user.email).first()
        if db_email:
            return TokenResponse(
                code=1,
                message="该邮箱已被注册"
            )
    
    # Validate username and password
    if len(user.username) < 3 or len(user.username) > 20:
        return TokenResponse(
            code=1,
            message="用户名长度应为3-20个字符"
        )
    
    if len(user.password) < 8 or len(user.password) > 128:
        return TokenResponse(
            code=1,
            message="密码长度应为8-128个字符"
        )
    
    # Validate username format (alphanumeric and underscore only)
    import re
    if not re.match(r'^[a-zA-Z0-9_]+$', user.username):
        return TokenResponse(
            code=1,
            message="用户名只能包含字母、数字和下划线"
        )
    
    # Validate email format
    if user.email:
        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', user.email):
            return TokenResponse(
                code=1,
                message="邮箱格式不正确"
            )
    
    # Create new user
    hashed_password = hash_password(user.password)
    new_user = User(
        username=user.username,
        password_hash=hashed_password,
        email=user.email,
        nickname=user.nickname or user.username,
        role="student",
        status="active"
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    return TokenResponse(
        code=0,
        message="注册成功",
        data={
            "user_id": new_user.id,
            "username": new_user.username,
            "nickname": new_user.nickname
        }
    )


@router.post("/login", response_model=TokenResponse)
def login(user: UserLogin, response: Response, db: Session = Depends(get_db)):
    """User login and return access token."""
    identifier = user.username.strip()
    # Find user by username or email
    db_user = db.query(User).filter(
        (User.username == identifier) | (User.email == identifier)
    ).first()
    if not db_user:
        return TokenResponse(
            code=1,
            message="用户名或密码错误"
        )
    
    # Check user status
    if db_user.status == "banned":
        return TokenResponse(
            code=1,
            message="账号已被禁用，请联系管理员"
        )
    
    if db_user.status == "inactive":
        return TokenResponse(
            code=1,
            message="账号未激活，请检查邮箱"
        )
    
    # Verify password
    if not verify_password(user.password, db_user.password_hash):
        return TokenResponse(
            code=1,
            message="用户名或密码错误"
        )
    
    if not db_user.password_hash.startswith("pbkdf2_sha256$"):
        db_user.password_hash = hash_password(user.password)
    # Update last login and login count
    db_user.last_login = datetime.utcnow()
    db_user.login_count = (db_user.login_count or 0) + 1
    db.commit()
    
    # Create access token
    access_token = create_access_token(
        data={"sub": db_user.username, "user_id": db_user.id, "role": db_user.role, "version": db_user.token_version or 0}
    )
    
    _set_session(response, access_token, ACCESS_TOKEN_EXPIRE_DAYS * 86400)
    return TokenResponse(
        code=0,
        message="登录成功",
        data={
            "token": access_token,
            "user": {
                "id": db_user.id,
                "username": db_user.username,
                "nickname": db_user.nickname,
                "email": db_user.email,
                "avatar": db_user.avatar,
                "role": db_user.role,
                "created_at": db_user.created_at.isoformat() if db_user.created_at else None,
                "last_login": db_user.last_login.isoformat() if db_user.last_login else None
            }
        }
    )


@router.get("/me", response_model=TokenResponse)
def get_current_user_info(username: str = Depends(verify_token), db: Session = Depends(get_db)):
    """Get current user information."""
    db_user = db.query(User).filter(User.username == username).first()
    if not db_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    return TokenResponse(
        code=0,
        message="获取成功",
        data={
            "id": db_user.id,
            "username": db_user.username,
            "nickname": db_user.nickname,
            "email": db_user.email,
            "avatar": db_user.avatar,
            "role": db_user.role,
            "status": db_user.status,
            "created_at": db_user.created_at.isoformat() if db_user.created_at else None,
            "last_login": db_user.last_login.isoformat() if db_user.last_login else None,
            "login_count": db_user.login_count
        }
    )


@router.put("/me", response_model=TokenResponse)
def update_user_info(
    user_update: UserUpdate,
    username: str = Depends(verify_token),
    db: Session = Depends(get_db)
):
    """Update current user information."""
    db_user = db.query(User).filter(User.username == username).first()
    if not db_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Update fields if provided
    if user_update.nickname is not None:
        db_user.nickname = user_update.nickname
    if user_update.email is not None:
        # Check email uniqueness
        existing = db.query(User).filter(User.email == user_update.email, User.id != db_user.id).first()
        if existing:
            return TokenResponse(code=1, message="该邮箱已被其他用户使用")
        db_user.email = user_update.email
    if user_update.avatar is not None:
        db_user.avatar = user_update.avatar
    
    db.commit()
    db.refresh(db_user)
    
    return TokenResponse(
        code=0,
        message="更新成功",
        data={
            "id": db_user.id,
            "username": db_user.username,
            "nickname": db_user.nickname,
            "email": db_user.email,
            "avatar": db_user.avatar
        }
    )


class PasswordChange(BaseModel):
    old_password: str
    new_password: str


@router.post("/change-password", response_model=TokenResponse)
def change_password(
    change: PasswordChange,
    username: str = Depends(verify_token),
    db: Session = Depends(get_db)
):
    """Change user password."""
    db_user = db.query(User).filter(User.username == username).first()
    if not db_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Verify old password
    if not verify_password(change.old_password, db_user.password_hash):
        return TokenResponse(code=1, message="原密码错误")
    
    # Validate new password
    if len(change.new_password) < 8 or len(change.new_password) > 128:
        return TokenResponse(code=1, message="新密码长度应为8-128个字符")
    
    # Update password
    db_user.password_hash = hash_password(change.new_password)
    db_user.token_version = (db_user.token_version or 0) + 1
    db.commit()
    
    return TokenResponse(code=0, message="密码修改成功")


@router.post("/logout", response_model=TokenResponse)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    principal = get_principal(request)
    db.merge(RevokedToken(token_id=principal.token_id, expires_at=principal.expires_at))
    db.query(RevokedToken).filter(RevokedToken.expires_at < datetime.utcnow()).delete()
    db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")
    return TokenResponse(
        code=0,
        message="退出成功"
    )
