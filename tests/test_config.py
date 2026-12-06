"""Tests de la validation de configuration au démarrage (fail fast)."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

BASE = {
    "POSTGRES_USER": "u",
    "POSTGRES_PASSWORD": "p",
    "POSTGRES_DB": "d",
    "DATABASE_URL": "sqlite://",
    "SECRET_KEY": "dev-key",
}
STRONG_KEY = "a" * 64


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    """
    pydantic-settings lit aussi les variables d'environnement du processus
    (ex. ENVIRONMENT=testing dans la CI) : on les retire pour tester les
    valeurs par défaut quel que soit l'environnement d'exécution.
    """
    for field in Settings.model_fields:
        monkeypatch.delenv(field, raising=False)


def _settings(**overrides) -> Settings:
    # _env_file=None : on ignore aussi le .env local
    return Settings(_env_file=None, **{**BASE, **overrides})


def test_development_accepts_simple_values():
    s = _settings()
    assert s.ENVIRONMENT == "development"
    assert s.LOG_FORMAT == "json"
    assert not s.is_production


def test_empty_secret_key_is_always_refused():
    with pytest.raises(ValidationError, match="SECRET_KEY ne peut pas"):
        _settings(SECRET_KEY="")


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"SECRET_KEY": "court"}, "SECRET_KEY doit"),
        ({"SECRET_KEY": "change_this_to_a_super_secret_key_at_least_32"}, "SECRET_KEY"),
        ({"DEBUG": True}, "DEBUG doit"),
        ({"ALLOWED_ORIGINS": ["*"]}, "ALLOWED_ORIGINS"),
    ],
)
def test_production_refuses_weak_configuration(overrides, message):
    safe = {"SECRET_KEY": STRONG_KEY, "ALLOWED_ORIGINS": ["https://pfe.ensa.ma"]}
    with pytest.raises(ValidationError, match=message):
        _settings(ENVIRONMENT="production", **{**safe, **overrides})


def test_production_accepts_safe_configuration():
    s = _settings(
        ENVIRONMENT="production",
        SECRET_KEY=STRONG_KEY,
        ALLOWED_ORIGINS=["https://pfe.ensa.ma"],
    )
    assert s.is_production


def test_unknown_environment_is_refused():
    with pytest.raises(ValidationError):
        _settings(ENVIRONMENT="prod")
