"""Tests de la planification des soutenances (US5)."""

from datetime import UTC, datetime, timedelta

import pytest

from app.models.project import Project, ProjectStatus
from app.models.user import UserRole
from tests.conftest import make_user

START = datetime.now(UTC).replace(microsecond=0) + timedelta(days=30)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


@pytest.fixture
def jury(db_session, test_supervisor):
    second, _ = make_user(db_session, "jury2@ensa-fes.ma", UserRole.SUPERVISOR)
    return [test_supervisor.id, second.id]


@pytest.fixture
def other_validated_project(db_session, test_student):
    project = Project(
        title="Second projet validé",
        description="Projet utilisé pour tester les conflits de créneaux.",
        status=ProjectStatus.VALIDATED,
        student_id=test_student.id,
    )
    db_session.add(project)
    db_session.commit()
    return project


def _plan(client, headers, project_id, jury_ids, start=START, room="Amphi A"):
    return client.post(
        "/defenses",
        json={
            "project_id": project_id,
            "date_time": _iso(start),
            "room": room,
            "jury_ids": jury_ids,
        },
        headers=headers,
    )


def test_admin_plans_defense(client, validated_project, jury, admin_auth_headers):
    res = _plan(client, admin_auth_headers, validated_project.id, jury)
    assert res.status_code == 201
    body = res.json()
    assert body["room"] == "Amphi A"
    assert sorted(u["id"] for u in body["jury_members"]) == sorted(jury)


def test_only_admin_can_plan(
    client, validated_project, jury, student_auth_headers, supervisor_auth_headers
):
    for headers in (student_auth_headers, supervisor_auth_headers):
        assert _plan(client, headers, validated_project.id, jury).status_code == 403


def test_project_must_be_validated(
    client, db_session, test_student, jury, admin_auth_headers
):
    draft = Project(
        title="Brouillon",
        description="Un brouillon ne peut pas être soutenu.",
        student_id=test_student.id,
    )
    db_session.add(draft)
    db_session.commit()
    assert _plan(client, admin_auth_headers, draft.id, jury).status_code == 409


def test_one_defense_per_project(client, validated_project, jury, admin_auth_headers):
    assert (
        _plan(client, admin_auth_headers, validated_project.id, jury).status_code == 201
    )
    later = START + timedelta(days=1)
    res = _plan(client, admin_auth_headers, validated_project.id, jury, start=later)
    assert res.status_code == 409


@pytest.mark.parametrize(
    "jury_ids_factory, expected",
    [
        (lambda jury, student: [jury[0]], 422),  # jury trop petit
        (lambda jury, student: [jury[0], jury[0]], 422),  # doublon
        (lambda jury, student: [jury[0], student], 422),  # étudiant dans le jury
        (lambda jury, student: [jury[0], 999_999], 422),  # utilisateur inconnu
    ],
)
def test_jury_validation(
    client,
    validated_project,
    jury,
    test_student,
    admin_auth_headers,
    jury_ids_factory,
    expected,
):
    ids = jury_ids_factory(jury, test_student.id)
    assert (
        _plan(client, admin_auth_headers, validated_project.id, ids).status_code
        == expected
    )


def test_defense_must_be_in_the_future(
    client, validated_project, jury, admin_auth_headers
):
    past = datetime.now(UTC) - timedelta(days=1)
    res = _plan(client, admin_auth_headers, validated_project.id, jury, start=past)
    assert res.status_code == 422


def test_room_conflict(
    client,
    db_session,
    validated_project,
    other_validated_project,
    jury,
    admin_auth_headers,
):
    assert (
        _plan(client, admin_auth_headers, validated_project.id, jury).status_code == 201
    )
    other_jury = [
        make_user(db_session, f"j{i}@ensa-fes.ma", UserRole.SUPERVISOR)[0].id
        for i in (3, 4)
    ]
    res = _plan(
        client,
        admin_auth_headers,
        other_validated_project.id,
        other_jury,
        start=START + timedelta(minutes=30),
    )
    assert res.status_code == 409
    assert "salle" in res.json()["detail"]


def test_jury_member_conflict(
    client, validated_project, other_validated_project, jury, admin_auth_headers
):
    assert (
        _plan(client, admin_auth_headers, validated_project.id, jury).status_code == 201
    )
    res = _plan(
        client,
        admin_auth_headers,
        other_validated_project.id,
        jury,
        start=START + timedelta(minutes=45),
        room="Salle B12",
    )
    assert res.status_code == 409
    assert "jury" in res.json()["detail"]


def test_back_to_back_defenses_are_allowed(
    client, validated_project, other_validated_project, jury, admin_auth_headers
):
    assert (
        _plan(client, admin_auth_headers, validated_project.id, jury).status_code == 201
    )
    res = _plan(
        client,
        admin_auth_headers,
        other_validated_project.id,
        jury,
        start=START + timedelta(hours=1),
    )
    assert res.status_code == 201


def test_visibility_by_role(
    client,
    db_session,
    validated_project,
    jury,
    admin_auth_headers,
    student_auth_headers,
    supervisor_auth_headers,
):
    defense_id = _plan(client, admin_auth_headers, validated_project.id, jury).json()[
        "id"
    ]
    _, outsider = make_user(db_session, "autre@ensa-fes.ma", UserRole.STUDENT)
    _, outsider_prof = make_user(db_session, "prof9@ensa-fes.ma", UserRole.SUPERVISOR)

    for headers in (admin_auth_headers, student_auth_headers, supervisor_auth_headers):
        assert len(client.get("/defenses", headers=headers).json()) == 1
        assert client.get(f"/defenses/{defense_id}", headers=headers).status_code == 200

    for headers in (outsider, outsider_prof):
        assert client.get("/defenses", headers=headers).json() == []
        assert client.get(f"/defenses/{defense_id}", headers=headers).status_code == 403


def test_reschedule_and_cancel(
    client, validated_project, jury, admin_auth_headers, student_auth_headers
):
    defense_id = _plan(client, admin_auth_headers, validated_project.id, jury).json()[
        "id"
    ]
    # Replanifier sur le même créneau ne doit pas entrer en conflit avec soi-même
    same = client.patch(
        f"/defenses/{defense_id}", json={"room": "Amphi B"}, headers=admin_auth_headers
    )
    assert same.status_code == 200
    assert same.json()["room"] == "Amphi B"

    moved = client.patch(
        f"/defenses/{defense_id}",
        json={"date_time": _iso(START + timedelta(days=2))},
        headers=admin_auth_headers,
    )
    assert moved.status_code == 200

    assert (
        client.patch(
            f"/defenses/{defense_id}", json={"room": "X"}, headers=student_auth_headers
        ).status_code
        == 403
    )
    assert (
        client.delete(f"/defenses/{defense_id}", headers=admin_auth_headers).status_code
        == 204
    )
    assert (
        client.get(f"/defenses/{defense_id}", headers=admin_auth_headers).status_code
        == 404
    )
