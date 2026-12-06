"""
Sondes de santé pour Docker, le déploiement et le monitoring.

- /health (liveness) : le processus répond. Ne dépend pas de la base, sinon une
  panne PostgreSQL ferait redémarrer l'app en boucle alors qu'elle n'y est pour rien.
- /ready (readiness) : l'app peut servir du trafic (base joignable). Utilisée par
  le script de déploiement avant de déclarer une version "en ligne".
"""

import logging

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db

router = APIRouter(tags=["monitoring"])
logger = logging.getLogger(__name__)


@router.get("/health", summary="Liveness : le processus répond")
def health():
    return {
        "status": "ok",
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
    }


@router.get("/ready", summary="Readiness : la base de données est joignable")
def ready(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        # Le détail reste dans les logs : pas de fuite d'informations côté client
        logger.exception("readiness check failed: database unreachable")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unavailable", "database": "unreachable"},
        )
    return {"status": "ready", "database": "ok"}
