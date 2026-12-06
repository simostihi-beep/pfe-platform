"""Point d'entrée principal de l'application FastAPI."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from app.core.config import settings
from app.core.logging import configure_logging
from app.core.middleware import request_context_middleware
from app.routers import (
    auth_router,
    defenses_router,
    health_router,
    milestones_router,
    projects_router,
    users_router,
    web_router,
)

configure_logging(settings.LOG_LEVEL, settings.LOG_FORMAT)

app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "Plateforme de gestion des projets de fin d'études (PFE) "
        "avec CI/CD, sécurité et observabilité. (ENSA Fès)"
    ),
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Identifiant de requête + log d'accès JSON
app.middleware("http")(request_context_middleware)

# Configuration CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Enregistrement des routers
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(projects_router)
app.include_router(milestones_router)
app.include_router(defenses_router)
app.include_router(web_router)

# Instrumentation Prometheus pour les métriques (/metrics)
# Les sondes et /metrics sont exclues pour ne pas fausser les métriques de trafic
Instrumentator(excluded_handlers=["/health", "/ready", "/metrics"]).instrument(
    app
).expose(app, endpoint="/metrics", include_in_schema=False)


@app.get("/", tags=["Root"])
def root():
    """Page d'accueil racine de l'API."""
    return {
        "message": f"Bienvenue sur l'API {settings.PROJECT_NAME}",
        "docs": "/docs",
        "health": "/health",
        "ready": "/ready",
        "metrics": "/metrics",
    }
