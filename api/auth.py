import datetime
import ssl
import uuid
from dataclasses import dataclass

import certifi
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from config import settings
from db import get_db
from models import AppUser

_bearer = HTTPBearer(auto_error=False)
_jwks_client: PyJWKClient | None = None


@dataclass(frozen=True)
class CurrentUser:
    id: uuid.UUID
    email: str
    display_name: str | None = None
    avatar_url: str | None = None


def _unauthorized(detail: str = "로그인이 필요합니다.") -> HTTPException:
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})


def _decode_token(token: str) -> dict:
    global _jwks_client
    if not settings.supabase_url:
        raise HTTPException(status_code=503, detail="Supabase 인증 설정이 필요합니다.")
    issuer = f"{settings.supabase_url.rstrip('/')}/auth/v1"
    if _jwks_client is None:
        ssl_context = ssl.create_default_context(cafile=certifi.where())
        _jwks_client = PyJWKClient(
            f"{issuer}/.well-known/jwks.json",
            cache_keys=True,
            ssl_context=ssl_context,
        )
    try:
        signing_key = _jwks_client.get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256", "ES256"],
            audience="authenticated",
            issuer=issuer,
            options={"require": ["exp", "iss", "sub", "aud"]},
        )
    except jwt.PyJWTError as exc:
        raise _unauthorized("유효하지 않거나 만료된 로그인입니다.") from exc
    except Exception as exc:  # JWKS network/configuration failures must not accept the token
        raise _unauthorized("로그인 정보를 확인할 수 없습니다.") from exc


def _upsert_user(db: Session, current: CurrentUser) -> None:
    user = db.get(AppUser, current.id)
    if user is None:
        by_email = db.execute(select(AppUser).where(AppUser.email == current.email)).scalar_one_or_none()
        user = by_email or AppUser(id=current.id, email=current.email)
        db.add(user)
    user.email = current.email
    user.display_name = current.display_name
    user.avatar_url = current.avatar_url
    user.last_seen_at = datetime.datetime.now(datetime.UTC)
    db.commit()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> CurrentUser:
    if not settings.auth_required:
        current = CurrentUser(
            id=uuid.UUID("00000000-0000-0000-0000-000000000001"),
            email="local-dev@qhub.local",
            display_name="Local developer",
        )
        _upsert_user(db, current)
        return current

    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()
    claims = _decode_token(credentials.credentials)
    email = str(claims.get("email") or "").strip().lower()
    if not email:
        raise _unauthorized("Google 이메일이 없는 로그인입니다.")
    allowed = settings.allowed_email_set
    if not allowed:
        raise HTTPException(status_code=503, detail="허용 이메일 목록이 설정되지 않았습니다.")
    if not settings.is_email_allowed(email):
        raise HTTPException(status_code=403, detail="Q-hub 사용이 허용되지 않은 계정입니다.")
    try:
        user_id = uuid.UUID(str(claims["sub"]))
    except (KeyError, ValueError) as exc:
        raise _unauthorized("사용자 식별자가 올바르지 않습니다.") from exc

    metadata = claims.get("user_metadata") or {}
    current = CurrentUser(
        id=user_id,
        email=email,
        display_name=metadata.get("full_name") or metadata.get("name"),
        avatar_url=metadata.get("avatar_url") or metadata.get("picture"),
    )
    _upsert_user(db, current)
    return current
