"""Routeur d'administration des utilisateurs (Admin uniquement)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.user import User, UserRole
from app.schemas.user import UserCreate, UserResponse
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Créer un utilisateur avec un rôle (encadrant, admin...)",
)
def create_user(
    data: UserCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([UserRole.ADMIN])),
):
    return UserService.create(db, data)


@router.get(
    "",
    response_model=list[UserResponse],
    summary="Lister les utilisateurs (ex. ?role=supervisor pour l'affectation)",
)
def list_users(
    role: UserRole | None = Query(None),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([UserRole.ADMIN])),
):
    return UserService.list(db, role)
