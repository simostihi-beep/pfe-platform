"""Tests du suivi d'avancement par jalons (US4)."""

from app.models.user import UserRole
from tests.conftest import make_user

MILESTONE = {"title": "Étude de l'existant", "due_date": "2027-03-01", "progress": 20}


def _add(client, project_id, headers, **overrides):
    return client.post(
        f"/projects/{project_id}/milestones",
        json={**MILESTONE, **overrides},
        headers=headers,
    )


def test_student_adds_milestone_and_progress_is_averaged(
    client, validated_project, student_auth_headers
):
    pid = validated_project.id
    assert _add(client, pid, student_auth_headers).status_code == 201
    assert _add(client, pid, student_auth_headers, progress=100).status_code == 201

    res = client.get(f"/projects/{pid}/progress", headers=student_auth_headers)
    assert res.status_code == 200
    assert res.json() == {
        "project_id": pid,
        "milestones_count": 2,
        "completed_milestones": 1,
        "progress": 60,
    }


def test_progress_is_zero_without_milestones(
    client, validated_project, supervisor_auth_headers
):
    res = client.get(
        f"/projects/{validated_project.id}/progress", headers=supervisor_auth_headers
    )
    assert res.json()["progress"] == 0


def test_milestone_requires_validated_project(client, student_auth_headers):
    created = client.post(
        "/projects",
        json={
            "title": "Sujet encore en brouillon",
            "description": "Un brouillon ne peut pas encore avoir de jalons.",
        },
        headers=student_auth_headers,
    )
    res = _add(client, created.json()["id"], student_auth_headers)
    assert res.status_code == 409


def test_supervisor_cannot_add_milestone(
    client, validated_project, supervisor_auth_headers
):
    assert (
        _add(client, validated_project.id, supervisor_auth_headers).status_code == 403
    )


def test_progress_must_stay_between_0_and_100(
    client, validated_project, student_auth_headers
):
    res = _add(client, validated_project.id, student_auth_headers, progress=120)
    assert res.status_code == 422


def test_student_updates_progress_but_not_comment(
    client, validated_project, student_auth_headers
):
    mid = _add(client, validated_project.id, student_auth_headers).json()["id"]

    ok = client.patch(
        f"/milestones/{mid}", json={"progress": 80}, headers=student_auth_headers
    )
    assert ok.status_code == 200
    assert ok.json()["progress"] == 80

    ko = client.patch(
        f"/milestones/{mid}", json={"comment": "auto"}, headers=student_auth_headers
    )
    assert ko.status_code == 403


def test_supervisor_comments_but_cannot_change_progress(
    client, validated_project, student_auth_headers, supervisor_auth_headers
):
    mid = _add(client, validated_project.id, student_auth_headers).json()["id"]

    ok = client.patch(
        f"/milestones/{mid}",
        json={"comment": "Bonne avancée, détailler l'architecture"},
        headers=supervisor_auth_headers,
    )
    assert ok.status_code == 200
    assert ok.json()["comment"].startswith("Bonne avancée")

    ko = client.patch(
        f"/milestones/{mid}", json={"progress": 100}, headers=supervisor_auth_headers
    )
    assert ko.status_code == 403


def test_outsiders_cannot_follow_project(
    client, db_session, validated_project, student_auth_headers
):
    mid = _add(client, validated_project.id, student_auth_headers).json()["id"]
    _, other_student = make_user(db_session, "intrus@ensa-fes.ma", UserRole.STUDENT)
    _, other_supervisor = make_user(
        db_session, "prof2@ensa-fes.ma", UserRole.SUPERVISOR
    )

    for headers in (other_student, other_supervisor):
        listing = client.get(
            f"/projects/{validated_project.id}/milestones", headers=headers
        )
        assert listing.status_code == 403
        update = client.patch(
            f"/milestones/{mid}", json={"progress": 10}, headers=headers
        )
        assert update.status_code == 403


def test_admin_has_full_access(
    client, validated_project, student_auth_headers, admin_auth_headers
):
    mid = _add(client, validated_project.id, student_auth_headers).json()["id"]
    res = client.patch(
        f"/milestones/{mid}",
        json={"progress": 50, "comment": "Vu par l'admin"},
        headers=admin_auth_headers,
    )
    assert res.status_code == 200
    listing = client.get(
        f"/projects/{validated_project.id}/milestones", headers=admin_auth_headers
    )
    assert len(listing.json()) == 1


def test_delete_milestone_rules(
    client, validated_project, student_auth_headers, supervisor_auth_headers
):
    mid = _add(client, validated_project.id, student_auth_headers).json()["id"]
    assert (
        client.delete(f"/milestones/{mid}", headers=supervisor_auth_headers).status_code
        == 403
    )
    assert (
        client.delete(f"/milestones/{mid}", headers=student_auth_headers).status_code
        == 204
    )
    assert (
        client.patch(
            f"/milestones/{mid}", json={"progress": 1}, headers=student_auth_headers
        ).status_code
        == 404
    )
