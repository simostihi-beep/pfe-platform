"""
Scénario complet, uniquement via l'API (sert aussi de script de démo) :
US6 auth -> US1 dépôt -> US2 validation -> US3 affectation -> US4 avancement
-> US5 soutenance.
"""

from datetime import UTC, datetime, timedelta


def _login(client, email, password="password123"):
    res = client.post("/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_full_pfe_workflow(client, test_admin):
    admin = _login(client, test_admin.email)

    # L'admin crée les encadrants ; l'étudiant s'inscrit lui-même (US6)
    supervisors = []
    for i in (1, 2):
        res = client.post(
            "/users",
            json={
                "email": f"prof{i}@ensa-fes.ma",
                "full_name": f"Pr. Encadrant {i}",
                "password": "password123",
                "role": "supervisor",
            },
            headers=admin,
        )
        supervisors.append(res.json()["id"])
    client.post(
        "/auth/register",
        json={
            "email": "etudiant@ensa-fes.ma",
            "full_name": "Étudiant PFE",
            "password": "password123",
        },
    )
    student = _login(client, "etudiant@ensa-fes.ma")
    prof1 = _login(client, "prof1@ensa-fes.ma")

    # US1 : dépôt puis soumission du sujet
    project = client.post(
        "/projects",
        json={
            "title": "Plateforme PFE avec CI/CD et monitoring",
            "description": "Gestion des sujets PFE, pipeline DevOps complet et Grafana.",
            "company": "ENSA Fès",
        },
        headers=student,
    ).json()
    pid = project["id"]
    assert project["status"] == "draft"
    submit = client.patch(
        f"/projects/{pid}/status", json={"status": "submitted"}, headers=student
    )
    assert submit.json()["status"] == "submitted"

    # US2 : validation commentée par un encadrant
    validated = client.patch(
        f"/projects/{pid}/status",
        json={"status": "validated", "comment": "Sujet riche, bon périmètre DevOps"},
        headers=prof1,
    ).json()
    assert validated["status"] == "validated"
    assert validated["review_comment"] == "Sujet riche, bon périmètre DevOps"

    # US3 : l'admin affecte officiellement l'encadrant
    assigned = client.post(
        f"/projects/{pid}/assign-supervisor",
        json={"supervisor_id": supervisors[0]},
        headers=admin,
    )
    assert assigned.json()["supervisor_id"] == supervisors[0]

    # US4 : l'étudiant suit son avancement, l'encadrant commente
    m1 = client.post(
        f"/projects/{pid}/milestones",
        json={"title": "Conception", "progress": 100},
        headers=student,
    ).json()
    client.post(
        f"/projects/{pid}/milestones",
        json={"title": "Pipeline CI/CD", "progress": 40},
        headers=student,
    )
    client.patch(f"/milestones/{m1['id']}", json={"comment": "Validé"}, headers=prof1)
    progress = client.get(f"/projects/{pid}/progress", headers=student).json()
    assert progress["progress"] == 70
    assert progress["completed_milestones"] == 1

    # US5 : planification de la soutenance, visible par l'étudiant
    when = datetime.now(UTC) + timedelta(days=60)
    defense = client.post(
        "/defenses",
        json={
            "project_id": pid,
            "date_time": when.isoformat(),
            "room": "Amphi A",
            "jury_ids": supervisors,
        },
        headers=admin,
    )
    assert defense.status_code == 201
    mine = client.get("/defenses", headers=student).json()
    assert [d["project_id"] for d in mine] == [pid]
