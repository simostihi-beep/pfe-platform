"""Routeur API REST pour le suivi d'avancement par jalons (US4)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User
from app.schemas.milestone import (
    MilestoneCreate,
    MilestoneResponse,
    MilestoneUpdate,
    ProjectProgress,
)
from app.services.milestone_service import MilestoneService

router = APIRouter(tags=["milestones"])


@router.post(
    "/projects/{project_id}/milestones",
    response_model=MilestoneResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ajouter un jalon à un projet validé (étudiant titulaire)",
)
def create_milestone(
    project_id: int,
    data: MilestoneCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return MilestoneService.create(db, project_id, data, current_user)


@router.get(
    "/projects/{project_id}/milestones",
    response_model=list[MilestoneResponse],
    summary="Lister les jalons d'un projet",
)
def list_milestones(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return MilestoneService.list_for_project(db, project_id, current_user)


@router.get(
    "/projects/{project_id}/progress",
    response_model=ProjectProgress,
    summary="Avancement global d'un projet (moyenne des jalons)",
)
def project_progress(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return MilestoneService.progress(db, project_id, current_user)


@router.patch(
    "/milestones/{milestone_id}",
    response_model=MilestoneResponse,
    summary="Mettre à jour un jalon (avancement par l'étudiant, commentaire par l'encadrant)",
)
def update_milestone(
    milestone_id: int,
    data: MilestoneUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """US4 : en tant qu'étudiant, je mets à jour l'avancement de mon projet."""
    return MilestoneService.update(db, milestone_id, data, current_user)


@router.delete(
    "/milestones/{milestone_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Supprimer un jalon",
)
def delete_milestone(
    milestone_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    MilestoneService.delete(db, milestone_id, current_user)
