"""Service métier pour la planification des soutenances (US5)."""

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.defense import Defense, defense_jury
from app.models.project import Project, ProjectStatus
from app.models.user import User, UserRole
from app.schemas.defense import DefenseCreate, DefenseUpdate
from app.services.project_service import ProjectService

# Durée d'un créneau : deux soutenances se chevauchent si moins d'1 h les sépare
SLOT = timedelta(hours=1)


class DefenseService:
    @staticmethod
    def get_defense(db: Session, defense_id: int) -> Defense:
        defense = db.get(Defense, defense_id)
        if not defense:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Soutenance introuvable"
            )
        return defense

    @staticmethod
    def _load_jury(db: Session, jury_ids: list[int]) -> list[User]:
        jury = db.query(User).filter(User.id.in_(jury_ids)).all()
        if len(jury) != len(jury_ids) or any(
            u.role != UserRole.SUPERVISOR for u in jury
        ):
            raise HTTPException(
                status_code=422,
                detail="Le jury doit être composé d'encadrants existants",
            )
        return jury

    @staticmethod
    def _check_slot(
        db: Session,
        start: datetime,
        room: str,
        jury_ids: list[int],
        exclude_id: int | None = None,
    ) -> None:
        """Refuse une salle ou un membre du jury déjà pris sur un créneau qui chevauche."""
        if start <= datetime.now(UTC):
            raise HTTPException(
                status_code=422,
                detail="La soutenance doit être planifiée dans le futur",
            )

        overlapping = db.query(Defense).filter(
            Defense.date_time > start - SLOT, Defense.date_time < start + SLOT
        )
        if exclude_id is not None:
            overlapping = overlapping.filter(Defense.id != exclude_id)

        if overlapping.filter(Defense.room == room).first():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"La salle {room} est déjà occupée sur ce créneau",
            )
        busy = (
            overlapping.join(defense_jury, defense_jury.c.defense_id == Defense.id)
            .filter(defense_jury.c.user_id.in_(jury_ids))
            .with_entities(defense_jury.c.user_id)
            .first()
        )
        if busy:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Le membre du jury {busy[0]} a déjà une soutenance sur ce créneau",
            )

    @staticmethod
    def create(db: Session, data: DefenseCreate) -> Defense:
        project = ProjectService.get_project_by_id(db, data.project_id)
        if project.status != ProjectStatus.VALIDATED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Seul un projet validé peut être soutenu",
            )
        if project.defense is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ce projet a déjà une soutenance planifiée",
            )

        jury = DefenseService._load_jury(db, data.jury_ids)
        DefenseService._check_slot(db, data.date_time, data.room, data.jury_ids)

        defense = Defense(
            project_id=project.id,
            date_time=data.date_time,
            room=data.room,
            jury_members=jury,
        )
        db.add(defense)
        db.commit()
        db.refresh(defense)
        return defense

    @staticmethod
    def update(db: Session, defense_id: int, data: DefenseUpdate) -> Defense:
        defense = DefenseService.get_defense(db, defense_id)
        changes = data.model_dump(exclude_unset=True)

        start = changes.get("date_time") or defense.date_time
        if start.tzinfo is None:  # SQLite renvoie des dates sans fuseau
            start = start.replace(tzinfo=UTC)
        room = changes.get("room") or defense.room
        jury_ids = changes.get("jury_ids") or [u.id for u in defense.jury_members]

        jury = DefenseService._load_jury(db, jury_ids)
        DefenseService._check_slot(db, start, room, jury_ids, exclude_id=defense.id)

        defense.date_time, defense.room, defense.jury_members = start, room, jury
        db.commit()
        db.refresh(defense)
        return defense

    @staticmethod
    def delete(db: Session, defense_id: int) -> None:
        db.delete(DefenseService.get_defense(db, defense_id))
        db.commit()

    @staticmethod
    def _visible_to(query, user: User):
        """Admin : tout ; encadrant : jury ou projets encadrés ; étudiant : la sienne."""
        if user.role == UserRole.ADMIN:
            return query
        query = query.join(Project, Project.id == Defense.project_id)
        if user.role == UserRole.STUDENT:
            return query.filter(Project.student_id == user.id)
        return query.filter(
            or_(
                Project.supervisor_id == user.id,
                Defense.jury_members.any(User.id == user.id),
            )
        )

    @staticmethod
    def list_for_user(db: Session, user: User) -> list[Defense]:
        query = DefenseService._visible_to(db.query(Defense), user)
        return query.order_by(Defense.date_time).all()

    @staticmethod
    def get_for_user(db: Session, defense_id: int, user: User) -> Defense:
        defense = DefenseService.get_defense(db, defense_id)
        visible = DefenseService._visible_to(
            db.query(Defense).filter(Defense.id == defense_id), user
        ).first()
        if visible is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Accès interdit à cette soutenance",
            )
        return defense
