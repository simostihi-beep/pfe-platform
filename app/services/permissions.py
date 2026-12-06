"""Règles d'accès communes aux ressources rattachées à un projet."""

from fastapi import HTTPException, status

from app.models.project import Project
from app.models.user import User, UserRole


def is_project_student(user: User, project: Project) -> bool:
    return user.role == UserRole.STUDENT and project.student_id == user.id


def is_project_supervisor(user: User, project: Project) -> bool:
    return user.role == UserRole.SUPERVISOR and project.supervisor_id == user.id


def ensure_can_follow(user: User, project: Project) -> None:
    """
    Suivi d'un projet (jalons, soutenance) : l'étudiant titulaire,
    l'encadrant affecté et l'administrateur.
    """
    if user.role == UserRole.ADMIN:
        return
    if is_project_student(user, project) or is_project_supervisor(user, project):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Accès réservé à l'étudiant, à l'encadrant du projet ou à l'admin",
    )
