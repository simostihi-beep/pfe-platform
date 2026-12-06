"""Tests de contrôle d'accès et de cycle de vie des projets (lecture, liste, MAJ, suppression)."""

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token, get_password_hash
from app.models.user import User, UserRole

PAYLOAD = {
    "title": "Plateforme de suivi des PFE avec monitoring",
    "description": "Application de suivi d'avancement avec CI/CD, Docker et Prometheus.",
    "company": "ENSA Fès",
}


@pytest.fixture
def other_student_headers(db_session) -> dict[str, str]:
    """Second étudiant, pour vérifier l'isolation entre étudiants."""
    user = User(
        email="other@ensa-fes.ma",
        password_hash=get_password_hash("password123"),
        full_name="Autre Étudiant",
        role=UserRole.STUDENT,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    token = create_access_token(subject=user.id, role=user.role.value)
    return {"Authorization": f"Bearer {token}"}


def _create(client: TestClient, headers: dict[str, str]) -> int:
    res = client.post("/projects", json=PAYLOAD, headers=headers)
    assert res.status_code == 201
    return res.json()["id"]


def _set_status(client, project_id, headers, status, comment=None):
    body = {"status": status}
    if comment:
        body["comment"] = comment
    return client.patch(f"/projects/{project_id}/status", json=body, headers=headers)


# ---------------------------------------------------------------------------
# Lecture
# ---------------------------------------------------------------------------


def test_student_can_read_own_project(client, student_auth_headers):
    project_id = _create(client, student_auth_headers)
    res = client.get(f"/projects/{project_id}", headers=student_auth_headers)
    assert res.status_code == 200
    assert res.json()["id"] == project_id


def test_student_cannot_read_other_students_project(
    client, student_auth_headers, other_student_headers
):
    project_id = _create(client, student_auth_headers)
    res = client.get(f"/projects/{project_id}", headers=other_student_headers)
    assert res.status_code == 403


def test_get_unknown_project_returns_404(client, student_auth_headers):
    assert (
        client.get("/projects/999999", headers=student_auth_headers).status_code == 404
    )


# ---------------------------------------------------------------------------
# Liste filtrée selon le rôle
# ---------------------------------------------------------------------------


def test_student_lists_only_own_projects(
    client, student_auth_headers, other_student_headers
):
    mine = _create(client, student_auth_headers)
    _create(client, other_student_headers)

    res = client.get("/projects", headers=student_auth_headers)
    assert res.status_code == 200
    assert [p["id"] for p in res.json()] == [mine]


def test_supervisor_does_not_see_drafts(
    client, student_auth_headers, supervisor_auth_headers
):
    draft_id = _create(client, student_auth_headers)
    submitted_id = _create(client, student_auth_headers)
    _set_status(client, submitted_id, student_auth_headers, "submitted")

    ids = [
        p["id"] for p in client.get("/projects", headers=supervisor_auth_headers).json()
    ]
    assert submitted_id in ids
    assert draft_id not in ids


def test_admin_sees_everything_and_can_filter_by_status(
    client, student_auth_headers, admin_auth_headers
):
    draft_id = _create(client, student_auth_headers)
    submitted_id = _create(client, student_auth_headers)
    _set_status(client, submitted_id, student_auth_headers, "submitted")

    all_ids = [
        p["id"] for p in client.get("/projects", headers=admin_auth_headers).json()
    ]
    assert {draft_id, submitted_id} <= set(all_ids)

    filtered = client.get("/projects?status=submitted", headers=admin_auth_headers)
    assert {p["id"] for p in filtered.json()} == {submitted_id}


# ---------------------------------------------------------------------------
# Mise à jour
# ---------------------------------------------------------------------------


def test_student_can_update_own_draft(client, student_auth_headers):
    project_id = _create(client, student_auth_headers)
    res = client.put(
        f"/projects/{project_id}",
        json={"title": "Nouveau titre du sujet PFE"},
        headers=student_auth_headers,
    )
    assert res.status_code == 200
    assert res.json()["title"] == "Nouveau titre du sujet PFE"


def test_student_cannot_update_other_students_project(
    client, student_auth_headers, other_student_headers
):
    project_id = _create(client, student_auth_headers)
    res = client.put(
        f"/projects/{project_id}",
        json={"title": "Tentative de modification"},
        headers=other_student_headers,
    )
    assert res.status_code == 403


def test_student_cannot_update_submitted_project(client, student_auth_headers):
    project_id = _create(client, student_auth_headers)
    _set_status(client, project_id, student_auth_headers, "submitted")
    res = client.put(
        f"/projects/{project_id}",
        json={"title": "Modification après soumission"},
        headers=student_auth_headers,
    )
    assert res.status_code == 400


# ---------------------------------------------------------------------------
# Workflow : transitions interdites
# ---------------------------------------------------------------------------


def test_cannot_submit_already_submitted_project(client, student_auth_headers):
    project_id = _create(client, student_auth_headers)
    assert (
        _set_status(client, project_id, student_auth_headers, "submitted").status_code
        == 200
    )
    assert (
        _set_status(client, project_id, student_auth_headers, "submitted").status_code
        == 400
    )


def test_supervisor_cannot_validate_a_draft(
    client, student_auth_headers, supervisor_auth_headers
):
    project_id = _create(client, student_auth_headers)
    res = _set_status(client, project_id, supervisor_auth_headers, "validated")
    assert res.status_code == 400


def test_other_student_cannot_submit_project(
    client, student_auth_headers, other_student_headers
):
    project_id = _create(client, student_auth_headers)
    res = _set_status(client, project_id, other_student_headers, "submitted")
    assert res.status_code == 403


def test_assign_supervisor_with_unknown_supervisor_returns_404(
    client, student_auth_headers, admin_auth_headers
):
    project_id = _create(client, student_auth_headers)
    res = client.post(
        f"/projects/{project_id}/assign-supervisor",
        json={"supervisor_id": 999_999},
        headers=admin_auth_headers,
    )
    assert res.status_code == 404


# ---------------------------------------------------------------------------
# Suppression
# ---------------------------------------------------------------------------


def test_student_can_delete_own_draft(client, student_auth_headers):
    project_id = _create(client, student_auth_headers)
    res = client.delete(f"/projects/{project_id}", headers=student_auth_headers)
    assert res.status_code == 204
    assert (
        client.get(f"/projects/{project_id}", headers=student_auth_headers).status_code
        == 404
    )


def test_student_cannot_delete_submitted_project(client, student_auth_headers):
    project_id = _create(client, student_auth_headers)
    _set_status(client, project_id, student_auth_headers, "submitted")
    res = client.delete(f"/projects/{project_id}", headers=student_auth_headers)
    assert res.status_code == 400


def test_student_cannot_delete_other_students_project(
    client, student_auth_headers, other_student_headers
):
    project_id = _create(client, student_auth_headers)
    res = client.delete(f"/projects/{project_id}", headers=other_student_headers)
    assert res.status_code == 403


def test_admin_can_delete_any_project(client, student_auth_headers, admin_auth_headers):
    project_id = _create(client, student_auth_headers)
    _set_status(client, project_id, student_auth_headers, "submitted")
    res = client.delete(f"/projects/{project_id}", headers=admin_auth_headers)
    assert res.status_code == 204
