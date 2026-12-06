"""Routeur API REST pour la planification des soutenances (US5)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.user import User, UserRole
from app.schemas.defense import DefenseCreate, DefenseResponse, DefenseUpdate
from app.services.defense_service import DefenseService

router = APIRouter(prefix="/defenses", tags=["defenses"])
admin_only = require_roles([UserRole.ADMIN])


@router.post(
    "",
    response_model=DefenseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Planifier une soutenance (Admin uniquement)",
)
def create_defense(
    data: DefenseCreate,
    db: Session = Depends(get_db),
    _: User = Depends(admin_only),
):
    """US5 : en tant qu'administrateur, je planifie une soutenance (date, salle, jury)."""
    return DefenseService.create(db, data)


@router.get(
    "",
    response_model=list[DefenseResponse],
    summary="Planning des soutenances visibles par l'utilisateur",
)
def list_defenses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return DefenseService.list_for_user(db, current_user)


@router.get(
    "/{defense_id}",
    response_model=DefenseResponse,
    summary="Consulter une soutenance",
)
def get_defense(
    defense_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return DefenseService.get_for_user(db, defense_id, current_user)


@router.patch(
    "/{defense_id}",
    response_model=DefenseResponse,
    summary="Replanifier une soutenance (Admin uniquement)",
)
def update_defense(
    defense_id: int,
    data: DefenseUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(admin_only),
):
    return DefenseService.update(db, defense_id, data)


@router.delete(
    "/{defense_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Annuler une soutenance (Admin uniquement)",
)
def delete_defense(
    defense_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(admin_only),
):
    DefenseService.delete(db, defense_id)
