# Plateforme de Gestion des Projets PFE avec CI/CD et Monitoring

Projet académique réalisé dans le cadre du module **DevOps et Conteneurisation** – **ENSA Fès, Génie Informatique**.

---

## 🛠️ Stack Technique
- **Backend :** FastAPI, SQLAlchemy, Alembic, Pydantic
- **Base de données :** PostgreSQL 16
- **Conteneurisation :** Docker (Multi-stage, non-root), Docker Compose
- **CI/CD :** GitHub Actions, GitHub Container Registry (GHCR)
- **Qualité & Sécurité :** Ruff, Black, Pytest, Coverage, Bandit, pip-audit, Trivy
- **Observabilité :** Prometheus, Grafana, Alertmanager, Loki, Promtail, cAdvisor, Node Exporter

---

## 🌿 Stratégie Git & Workflow
- **`main`** : Branche de production, protégée (déploiement / tags de version).
- **`develop`** : Branche principale d'intégration, protégée.
- **`feature/<issue>-<nom>`** : Branches dérivées de `develop` pour chaque fonctionnalité.
- **Commits :** Respect strict de la convention **Conventional Commits** (`feat:`, `fix:`, `ci:`, `docs:`, `chore:`).

---

## 🚀 Démarrage Rapide (Environnement local)

### 1. Prérequis
- [Docker](https://docs.docker.com/get-docker/) & Docker Compose
- Python 3.12+ (optionnel si exécution via Docker)
- Git

### 2. Cloner le projet
```bash
git clone <URL_DU_DEPOT>
cd pfe-platform
```

### 3. Configurer l'environnement
Copiez le fichier d'exemple pour initialiser vos variables locales :
```bash
cp .env.example .env
```

### 4. Lancer la stack avec Docker Compose
```bash
docker compose up -d --build   # ou : make up
```

Au démarrage, le service `migrate` applique les migrations Alembic (`alembic upgrade head`)
puis s'arrête ; l'API ne démarre qu'une fois le schéma à jour. La base n'expose aucun port :
elle n'est joignable que depuis le réseau Docker `backend`.

- **Application Web / API :** [http://localhost:8000](http://localhost:8000)
- **Documentation OpenAPI :** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Healthcheck :** [http://localhost:8000/health](http://localhost:8000/health)

---

## ✅ Qualité & Sécurité (reproduire la CI en local)

```bash
make install    # dépendances (prod + dev)
make ci         # lint (Ruff + Black) + tests avec couverture ≥ 75 % + Bandit + pip-audit
```

La CI GitHub Actions exécute 4 jobs bloquants sur chaque Pull Request :

| Job | Contenu |
|---|---|
| `lint` | Ruff, Black |
| `test` | Migrations Alembic sur PostgreSQL, Pytest, couverture ≥ 75 % |
| `security` | Bandit (code), pip-audit (dépendances) |
| `build-scan` | Build de l'image Docker + scan Trivy (CRITICAL/HIGH) |

Un scan complet (pip-audit, Bandit, Trivy image + dépôt) tourne aussi chaque lundi (`security.yml`).
Les actions de sécurité tierces sont **épinglées par SHA de commit** (jamais par tag mutable).

---

## 📦 Livraison continue (CD)

Le workflow `cd.yml` construit l'image, la scanne avec Trivy **avant** publication, puis la pousse sur GHCR (`ghcr.io/simostihi-beep/pfe-platform`) :

| Événement | Tags publiés | Environnement GitHub |
|---|---|---|
| push sur `develop` | `develop`, `sha-xxxxxxx` | `staging` |
| tag `vX.Y.Z` | `X.Y.Z`, `X.Y`, `latest`, `sha-xxxxxxx` | `prod` (approbation manuelle) |

```bash
git tag v1.0.0 && git push origin v1.0.0   # publie la version 1.0.0
```

### Déployer (staging / prod)

```bash
cp .env.prod.example .env.staging          # puis remplacer les secrets
make deploy ENV=staging TAG=develop        # pull + migrations + smoke test /ready
make create-admin ENV=staging              # premier administrateur
```

En cas d'échec du smoke test, la version précédente est redéployée automatiquement.
Guide complet (environnements GitHub, secrets, rollback, dépannage) : [`docs/deploiement.md`](docs/deploiement.md).

---

## 🩺 Observabilité de base

| Endpoint | Rôle |
|---|---|
| `/health` | *Liveness* : le processus répond (utilisé par le `HEALTHCHECK` Docker), renvoie la version |
| `/ready` | *Readiness* : la base est joignable (503 sinon), utilisé par le déploiement |
| `/metrics` | Métriques Prometheus |

Les logs sont en JSON sur la sortie standard (`LOG_FORMAT=text` pour le dev), avec un
`request_id` repris de l'en-tête `X-Request-ID` ou généré, et renvoyé dans la réponse.

