"""Tests de l'inscription publique et de l'administration des utilisateurs."""

from app.commands import create_admin
from app.models.user import User, UserRole
from app.services.user_service import UserService

NEW_USER = {
    "email": "pirate@ensa-fes.ma",
    "full_name": "Utilisateur Malveillant",
    "password": "password123",
}


def test_register_cannot_self_assign_admin_role(client):
    """Faille corrigée : le rôle envoyé à l'inscription est ignoré."""
    res = client.post("/auth/register", json={**NEW_USER, "role": "admin"})
    assert res.status_code == 201
    assert res.json()["role"] == "student"


def test_admin_creates_supervisor_and_lists_by_role(client, admin_auth_headers):
    res = client.post(
        "/users",
        json={
            "email": "prof@ensa-fes.ma",
            "full_name": "Pr. Encadrant",
            "password": "password123",
            "role": "supervisor",
        },
        headers=admin_auth_headers,
    )
    assert res.status_code == 201
    assert res.json()["role"] == "supervisor"

    dup = client.post(
        "/users",
        json={**NEW_USER, "email": "prof@ensa-fes.ma"},
        headers=admin_auth_headers,
    )
    assert dup.status_code == 400

    listing = client.get("/users?role=supervisor", headers=admin_auth_headers)
    assert [u["email"] for u in listing.json()] == ["prof@ensa-fes.ma"]


def test_user_management_is_admin_only(
    client, student_auth_headers, supervisor_auth_headers
):
    for headers in (student_auth_headers, supervisor_auth_headers):
        assert client.get("/users", headers=headers).status_code == 403
        assert (
            client.post(
                "/users", json={**NEW_USER, "role": "admin"}, headers=headers
            ).status_code
            == 403
        )


def test_ensure_admin_is_idempotent(db_session):
    assert UserService.ensure_admin(db_session, "root@ensa-fes.ma", "secret123", "Root")
    assert not UserService.ensure_admin(
        db_session, "root@ensa-fes.ma", "secret123", "Root"
    )
    admin = db_session.query(User).filter_by(email="root@ensa-fes.ma").one()
    assert admin.role == UserRole.ADMIN


def test_create_admin_command_requires_credentials(monkeypatch, capsys):
    monkeypatch.delenv("ADMIN_EMAIL", raising=False)
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    assert create_admin.main() == 1
    assert "requis" in capsys.readouterr().err
