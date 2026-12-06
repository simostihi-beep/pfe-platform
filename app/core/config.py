from typing import List, Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Environnements où une configuration faible doit empêcher le démarrage
STRICT_ENVIRONMENTS = {"staging", "production"}
MIN_SECRET_KEY_LENGTH = 32


class Settings(BaseSettings):
    # ==========================================================================
    # Métadonnées Application
    # ==========================================================================
    PROJECT_NAME: str = "Plateforme de Gestion des Projets PFE"
    ENVIRONMENT: Literal["development", "testing", "staging", "production"] = (
        "development"
    )
    DEBUG: bool = False
    APP_PORT: int = 8000
    # Version de l'image déployée (injectée par la CD, affichée par /health)
    APP_VERSION: str = "dev"

    # ==========================================================================
    # Base de données PostgreSQL
    # ==========================================================================
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    DATABASE_URL: str

    # ==========================================================================
    # Sécurité & Authentification JWT
    # ==========================================================================
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # ==========================================================================
    # CORS (liste JSON, ex. ["https://pfe.example.com"])
    # ==========================================================================
    ALLOWED_ORIGINS: List[str] = ["*"]

    # ==========================================================================
    # Logs
    # ==========================================================================
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    LOG_FORMAT: Literal["json", "text"] = "json"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def check_production_safety(self) -> "Settings":
        """Échoue au démarrage (fail fast) si la configuration n'est pas sûre."""
        if not self.SECRET_KEY:
            raise ValueError("SECRET_KEY ne peut pas être vide")

        if self.ENVIRONMENT in STRICT_ENVIRONMENTS:
            problems = []
            if len(
                self.SECRET_KEY
            ) < MIN_SECRET_KEY_LENGTH or self.SECRET_KEY.startswith("change_this"):
                problems.append(
                    f"SECRET_KEY doit être aléatoire et faire au moins "
                    f"{MIN_SECRET_KEY_LENGTH} caractères (openssl rand -hex 32)"
                )
            if self.DEBUG:
                problems.append("DEBUG doit être false")
            if "*" in self.ALLOWED_ORIGINS:
                problems.append("ALLOWED_ORIGINS ne doit pas contenir '*'")
            if problems:
                raise ValueError(
                    f"Configuration refusée en {self.ENVIRONMENT} : "
                    + " ; ".join(problems)
                )
        return self

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"


# Singleton réutilisable dans toute l'application
settings = Settings()
