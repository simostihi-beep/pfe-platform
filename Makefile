.PHONY: help install dev lint format test coverage security ci clean up down logs migrate deploy create-admin status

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
	@echo "  make deploy ENV=staging TAG=develop  - Déploie une image GHCR (rollback auto)"
	@echo "  make create-admin ENV=staging        - Crée le premier administrateur"
	@echo "  make status ENV=staging              - État des conteneurs déployés"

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

# ---------------------------------------------------------------------------
# Déploiement manuel staging / prod (voir docs/deploiement.md)
# ---------------------------------------------------------------------------
ENV ?= staging
PROD_COMPOSE = ENV_FILE=.env.$(ENV) IMAGE_TAG=$$(cat .deploy/$(ENV).tag) \
	docker compose -p pfe-$(ENV) -f docker-compose.prod.yml --env-file .env.$(ENV)

deploy:
	@test -n "$(TAG)" || (echo "Usage : make deploy ENV=staging|prod TAG=<tag>" && exit 2)
	./scripts/deploy.sh $(ENV) $(TAG)

create-admin:
	$(PROD_COMPOSE) run --rm --no-deps migrate python -m app.commands.create_admin

status:
	$(PROD_COMPOSE) ps
