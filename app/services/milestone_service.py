"""Service métier pour le suivi d'avancement par jalons (US4)."""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.milestone import Milestone
from app.models.project import Project, ProjectStatus
from app.models.user import User, UserRole
from app.schemas.milestone import MilestoneCreate, MilestoneUpdate, ProjectProgress
from app.services.permissions import (
    ensure_can_follow,
    is_project_student,
    is_project_supervisor,
)
from app.services.project_service import ProjectService

# Champs que chaque rôle peut modifier sur un jalon
STUDENT_FIELDS = {"title", "due_date", "progress"}
SUPERVISOR_FIELDS = {"comment"}


class MilestoneService:
    @staticmethod
    def get_milestone(db: Session, milestone_id: int) -> Milestone:
        milestone = db.get(Milestone, milestone_id)
        if not milestone:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Jalon introuvable"
            )
        return milestone

    @staticmethod
    def create(
        db: Session, project_id: int, data: MilestoneCreate, user: User
    ) -> Milestone:
        """Seul l'étudiant titulaire (ou l'admin) planifie les jalons d'un projet validé."""
        project = ProjectService.get_project_by_id(db, project_id)
        if user.role != UserRole.ADMIN and not is_project_student(user, project):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Seul l'étudiant titulaire peut ajouter un jalon",
            )
        if project.status != ProjectStatus.VALIDATED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Les jalons ne peuvent être ajoutés qu'à un projet validé",
            )

        milestone = Milestone(project_id=project.id, **data.model_dump())
        db.add(milestone)
        db.commit()
        db.refresh(milestone)
        return milestone

    @staticmethod
    def list_for_project(db: Session, project_id: int, user: User) -> list[Milestone]:
        project = ProjectService.get_project_by_id(db, project_id)
        ensure_can_follow(user, project)
        return (
            db.query(Milestone)
            .filter(Milestone.project_id == project.id)
            .order_by(Milestone.due_date.is_(None), Milestone.due_date, Milestone.id)
            .all()
        )

    @staticmethod
    def update(
        db: Session, milestone_id: int, data: MilestoneUpdate, user: User
    ) -> Milestone:
        """
        - Étudiant titulaire : titre, échéance, avancement.
        - Encadrant affecté : commentaire uniquement.
        - Admin : tous les champs.
        """
        milestone = MilestoneService.get_milestone(db, milestone_id)
        project: Project = milestone.project
        changes = data.model_dump(exclude_unset=True)

        if user.role == UserRole.ADMIN:
            allowed = STUDENT_FIELDS | SUPERVISOR_FIELDS
        elif is_project_student(user, project):
            allowed = STUDENT_FIELDS
        elif is_project_supervisor(user, project):
            allowed = SUPERVISOR_FIELDS
        else:
            allowed = set()

        forbidden = set(changes) - allowed
        if not allowed or forbidden:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Modification non autorisée : {', '.join(sorted(forbidden)) or 'jalon'}",
            )

        for field, value in changes.items():
            setattr(milestone, field, value)
        db.commit()
        db.refresh(milestone)
        return milestone

    @staticmethod
    def delete(db: Session, milestone_id: int, user: User) -> None:
        milestone = MilestoneService.get_milestone(db, milestone_id)
        if user.role != UserRole.ADMIN and not is_project_student(
            user, milestone.project
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Seul l'étudiant titulaire peut supprimer un jalon",
            )
        db.delete(milestone)
        db.commit()

    @staticmethod
    def progress(db: Session, project_id: int, user: User) -> ProjectProgress:
        """Avancement global = moyenne des pourcentages des jalons (0 si aucun jalon)."""
        milestones = MilestoneService.list_for_project(db, project_id, user)
        count = len(milestones)
        average = round(sum(m.progress for m in milestones) / count) if count else 0
        return ProjectProgress(
            project_id=project_id,
            milestones_count=count,
            completed_milestones=sum(1 for m in milestones if m.progress == 100),
            progress=average,
        )
