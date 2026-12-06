"""Tests de sécurité : JWT (création / validation) et dépendances d'authentification."""

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    get_password_hash,
    verify_password,
)

# ---------------------------------------------------------------------------
# Hachage des mots de passe
# ---------------------------------------------------------------------------


def test_password_hash_is_not_plaintext_and_verifies():
    hashed = get_password_hash("password123")
    assert hashed != "password123"
    assert verify_password("password123", hashed)
    assert not verify_password("autre-mot-de-passe", hashed)


# ---------------------------------------------------------------------------
# Création / décodage des JWT
# ---------------------------------------------------------------------------


def test_access_token_roundtrip_contains_subject_and_role():
    token = create_access_token(subject=42, role="admin")
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == "42"
    assert payload["role"] == "admin"
    assert payload["exp"] > payload["iat"]


def test_access_token_custom_expiration_is_respected():
    token = create_access_token(
        subject=1, role="student", expires_delta=timedelta(minutes=5)
    )
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["exp"] - payload["iat"] == 5 * 60


def test_expired_token_is_rejected():
    token = create_access_token(
        subject=1, role="student", expires_delta=timedelta(seconds=-10)
    )
    assert decode_access_token(token) is None


@pytest.mark.filterwarnings("ignore:The HMAC key is")
def test_token_signed_with_wrong_key_is_rejected():
    forged = jwt.encode(
        {"sub": "1", "role": "admin"}, "mauvaise-cle", algorithm=settings.ALGORITHM
    )
    assert decode_access_token(forged) is None


def test_token_with_none_algorithm_is_rejected():
    """Attaque classique `alg: none` : un token non signé ne doit jamais passer."""
    unsigned = jwt.encode(
        {
            "sub": "1",
            "role": "admin",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        key=None,
        algorithm="none",
    )
    assert decode_access_token(unsigned) is None


@pytest.mark.filterwarnings("ignore:The HMAC key is")
def test_token_with_other_hmac_algorithm_is_rejected():
    """La liste d'algorithmes est explicite : HS512 n'est pas accepté si HS256 est configuré."""
    other_alg = "HS512" if settings.ALGORITHM != "HS512" else "HS384"
    token = jwt.encode(
        {
            "sub": "1",
            "role": "admin",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        settings.SECRET_KEY,
        algorithm=other_alg,
    )
    assert decode_access_token(token) is None


def test_garbage_token_is_rejected():
    assert decode_access_token("ceci.nest.pas.un.jwt") is None


# ---------------------------------------------------------------------------
# Dépendances FastAPI (get_current_user / require_roles) via l'API
# ---------------------------------------------------------------------------


def test_protected_route_without_token_returns_401(client: TestClient):
    assert client.get("/auth/me").status_code == 401


def test_protected_route_with_invalid_token_returns_401(client: TestClient):
    res = client.get("/auth/me", headers={"Authorization": "Bearer invalide"})
    assert res.status_code == 401
    assert res.headers["www-authenticate"] == "Bearer"


def test_token_without_subject_returns_401(client: TestClient):
    token = jwt.encode(
        {
            "role": "student",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    res = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401


def test_token_with_non_numeric_subject_returns_401(client: TestClient):
    token = create_access_token(subject="pas-un-entier", role="student")
    res = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401


def test_token_for_unknown_user_returns_401(client: TestClient):
    token = create_access_token(subject=999_999, role="student")
    res = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401


@pytest.mark.parametrize("route_role", ["student", "supervisor"])
def test_non_admin_cannot_assign_supervisor(
    client: TestClient,
    student_auth_headers,
    supervisor_auth_headers,
    test_supervisor,
    route_role,
):
    """RBAC : l'affectation d'un encadrant est réservée à l'administrateur."""
    headers = (
        student_auth_headers if route_role == "student" else supervisor_auth_headers
    )
    res = client.post(
        "/projects/1/assign-supervisor",
        json={"supervisor_id": test_supervisor.id},
        headers=headers,
    )
    assert res.status_code == 403
