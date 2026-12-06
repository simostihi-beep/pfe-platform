.PHONY: help install dev lint format test coverage security ci clean up down logs migrate

help:
	@echo "Commandes disponibles :"
	@echo "  make install    - Installe les dépendances du projet"
	@echo "  make dev        - Lance le serveur de développement FastAPI"
	@echo "  make lint       - Vérifie le style du code (Ruff + Black)"
	@echo "  make format     - Reformate le code automatiquement"
	@echo "  make test       - Exécute les tests unitaires et d'intégration"
	@echo "  make coverage   - Exécute les tests avec rapport de couverture"
	@echo "  make security   - Analyse de securite (Bandit + pip-audit)"
	@echo "  make ci         - Reproduit la CI en local (lint + couverture + securite)"
	@echo "  make clean      - Nettoie les fichiers de cache Python"
	@echo "  make up         - Lance la stack Docker de dev (migrations comprises)"
	@echo "  make down       - Arrête la stack Docker de dev"
	@echo "  make logs       - Suit les logs de l'API"
	@echo "  make migrate    - Rejoue les migrations Alembic dans Docker"

install:
	pip install -r requirements.txt -r requirements-dev.txt

dev:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

lint:
	ruff check .
	black --check .

format:
	ruff check --fix .
	black .

test:
	pytest

coverage:
	pytest --cov=app --cov-report=term-missing --cov-report=xml --cov-fail-under=75

security:
	bandit -r app -ll
	pip-audit -r requirements.txt

ci: lint coverage security

clean:
	rm -rf .pytest_cache .coverage coverage.xml
	find . -type d -name __pycache__ -exec rm -rf {} +

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f api

migrate:
	docker compose run --rm migrate
