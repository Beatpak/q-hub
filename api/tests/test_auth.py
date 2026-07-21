import uuid
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

import auth


def test_missing_token_is_unauthorized(monkeypatch):
    monkeypatch.setattr(auth.settings, "auth_required", True)
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(credentials=None, db=MagicMock())
    assert exc.value.status_code == 401


def test_disallowed_email_is_forbidden(monkeypatch):
    monkeypatch.setattr(auth.settings, "auth_required", True)
    monkeypatch.setattr(auth.settings, "allowed_emails", "allowed@example.com")
    monkeypatch.setattr(
        auth,
        "_decode_token",
        lambda token: {"sub": str(uuid.uuid4()), "email": "blocked@example.com"},
    )
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="token")
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(credentials=credentials, db=MagicMock())
    assert exc.value.status_code == 403


def test_allowed_email_uses_verified_identity(monkeypatch):
    user_id = uuid.uuid4()
    monkeypatch.setattr(auth.settings, "auth_required", True)
    monkeypatch.setattr(auth.settings, "allowed_emails", "allowed@example.com")
    monkeypatch.setattr(
        auth,
        "_decode_token",
        lambda token: {
            "sub": str(user_id),
            "email": "Allowed@Example.com",
            "user_metadata": {"full_name": "QA User"},
        },
    )
    monkeypatch.setattr(auth, "_upsert_user", lambda db, current: None)
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="token")
    current = auth.get_current_user(credentials=credentials, db=MagicMock())
    assert current.id == user_id
    assert current.email == "allowed@example.com"
    assert current.display_name == "QA User"


def test_company_domain_wildcard_allows_matching_email(monkeypatch):
    user_id = uuid.uuid4()
    monkeypatch.setattr(auth.settings, "auth_required", True)
    monkeypatch.setattr(auth.settings, "allowed_emails", "*@aswemake.com")
    monkeypatch.setattr(
        auth,
        "_decode_token",
        lambda token: {"sub": str(user_id), "email": "qa.user@aswemake.com"},
    )
    monkeypatch.setattr(auth, "_upsert_user", lambda db, current: None)
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="token")
    current = auth.get_current_user(credentials=credentials, db=MagicMock())
    assert current.email == "qa.user@aswemake.com"


@pytest.mark.parametrize("email", ["user@evilaswemake.com", "user@sub.aswemake.com", "user@example.com"])
def test_company_domain_wildcard_rejects_other_domains(monkeypatch, email):
    monkeypatch.setattr(auth.settings, "auth_required", True)
    monkeypatch.setattr(auth.settings, "allowed_emails", "*@aswemake.com")
    monkeypatch.setattr(auth, "_decode_token", lambda token: {"sub": str(uuid.uuid4()), "email": email})
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="token")
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(credentials=credentials, db=MagicMock())
    assert exc.value.status_code == 403
