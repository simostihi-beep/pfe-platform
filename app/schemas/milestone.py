"""Schémas Pydantic pour les jalons d'avancement (US4)."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class MilestoneCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    due_date: date | None = None
    progress: int = Field(0, ge=0, le=100, description="Avancement en %")


class MilestoneUpdate(BaseModel):
    title: str | None = Field(None, min_length=3, max_length=255)
    due_date: date | None = None
    progress: int | None = Field(None, ge=0, le=100)
    comment: str | None = Field(None, description="Commentaire de l'encadrant")


class MilestoneResponse(BaseModel):
    id: int
    project_id: int
    title: str
    due_date: date | None = None
    progress: int
    comment: str | None = None

    model_config = ConfigDict(from_attributes=True)


class ProjectProgress(BaseModel):
    project_id: int
    milestones_count: int
    completed_milestones: int
    progress: int = Field(..., description="Moyenne de l'avancement des jalons, en %")
