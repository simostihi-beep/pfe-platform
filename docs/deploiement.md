# Déploiement (staging / prod)

## 1. Vue d'ensemble

```
PR ──► CI (lint, test, security, build-scan) ──► merge sur develop
                                                    │
                                                    ▼
                         CD : build ► Trivy ► push ghcr.io/…:develop, :sha-xxxxxxx
                                                    │
                              make deploy ENV=staging TAG=develop   (à la main)

tag vX.Y.Z ──► CD (environnement prod, approbation) ► push :X.Y.Z, :X.Y, :latest
                                                    │
                              make deploy ENV=prod TAG=X.Y.Z        (à la main)
```

- **Build une seule fois, déployer partout** : staging et prod tournent la même image,
  seule la configuration (`.env.staging` / `.env.prod`) change.
- **Rien n'est construit sur la machine cible** : `docker-compose.prod.yml` ne fait que
  tirer l'image GHCR dont le tag est donné par `IMAGE_TAG`.
- **Les migrations passent avant l'API** (service `migrate`), et le déploiement n'est
  déclaré réussi que si `/ready` répond.

## 2. Configuration GitHub (une seule fois)

### Environnements

*Settings → Environments → New environment* :

| Environnement | Réglages |
|---|---|
| `staging` | aucun reviewer ; *Deployment branches* : `develop` |
| `prod` | *Required reviewers* : toi ; *Deployment branches and tags* : tag `v*` |

Avec `prod` protégé, la publication d'une version (`git push origin vX.Y.Z`) attend ton
approbation dans l'onglet *Actions* avant de pousser l'image.

### Variables et secrets de la CI

Déjà utilisés par `ci.yml` (*Settings → Secrets and variables → Actions*) :

| Type | Nom |
|---|---|
| Variable | `POSTGRES_USER`, `POSTGRES_DB` |
| Secret | `POSTGRES_PASSWORD`, `SECRET_KEY` (non vide) |

La CD n'a besoin d'aucun secret : elle publie avec le `GITHUB_TOKEN` (`packages: write`).

### Protection des branches

*Settings → Branches* (ou *Rules*) sur `main` et `develop` : PR obligatoire et checks
requis `lint`, `test`, `security`, `build-scan`.

### Visibilité de l'image

Le premier push crée le paquet `pfe-platform` (profil → *Packages*). Deux options :
- le passer en **public** (*Package settings → Change visibility*) : aucun login à faire ;
- le garder privé : `docker login ghcr.io -u <user>` avec un token *classic* `read:packages`.

## 3. Préparer la machine cible

Prérequis : Docker avec le plugin Compose, et une copie du dépôt (seuls
`docker-compose.prod.yml`, `scripts/`, `Makefile` et `.env.prod.example` servent).

```bash
cp .env.prod.example .env.staging
cp .env.prod.example .env.prod
```

À modifier dans chaque fichier :

| Variable | staging | prod |
|---|---|---|
| `ENVIRONMENT` | `staging` | `production` |
| `APP_PORT` | `8001` | `8000` |
| `SECRET_KEY` | `openssl rand -hex 32` | une autre valeur |
| `POSTGRES_PASSWORD` + `DATABASE_URL` | `openssl rand -base64 24` | une autre valeur |
| `ALLOWED_ORIGINS` | `["http://localhost:8001"]` | `["http://localhost:8000"]` |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | compte admin initial | compte admin initial |

Si une valeur reste faible, l'application **refuse de démarrer** et le message l'indique
(`Configuration refusée en production : …`) : c'est voulu.

## 4. Déployer

```bash
make deploy ENV=staging TAG=develop        # dernière version de develop
make create-admin ENV=staging              # une fois, crée l'admin initial
make status ENV=staging

make deploy ENV=prod TAG=1.0.0             # une version publiée par un tag
```

Ce que fait `scripts/deploy.sh` :
1. `docker compose pull` de l'image `:TAG` ;
2. `up -d` : `db` → `migrate` (`alembic upgrade head`) → `api` ;
3. smoke test : `GET /ready` jusqu'à 30 essais espacés de 2 s ;
4. succès : le tag est mémorisé dans `.deploy/<env>.tag` ;
5. échec : affichage des logs, puis **rollback automatique** sur le tag précédent.

Vérifications :

```bash
curl localhost:8000/health   # {"status":"ok","version":"1.0.0",...}
curl localhost:8000/ready    # {"status":"ready","database":"ok"}
docker compose -p pfe-prod logs api | tail -5   # une ligne JSON par requête
```

## 5. Rollback

- **Automatique** : si `/ready` ne répond pas après un déploiement.
- **Manuel** : redéployer un tag antérieur, ex. `make deploy ENV=prod TAG=1.0.0`.
  Les tags `sha-xxxxxxx` permettent de revenir à n'importe quel commit de `develop`.

Limite à connaître : le rollback change l'image, **pas le schéma de la base**. Les
migrations doivent donc rester compatibles avec la version précédente (ajouter une
colonne nullable, puis supprimer l'ancienne dans une version ultérieure : *expand /
contract*). Pour annuler une migration : `alembic downgrade -1` depuis le service `migrate`.

## 6. Dépannage

| Symptôme | Cause probable |
|---|---|
| `IMAGE_TAG est requis` | `docker compose` lancé sans passer par `make deploy` |
| `denied` au `pull` | paquet GHCR privé et pas de `docker login ghcr.io` |
| `migrate` en erreur | `DATABASE_URL` incohérent avec `POSTGRES_*` ; voir `docker compose -p pfe-<env> logs migrate` |
| `Configuration refusée en …` | valeur d'exemple encore présente dans `.env.<env>` |
| `port is already allocated` | staging et prod sur le même `APP_PORT` |

## 7. Critères de la semaine 4

- [ ] Un tag `v*` produit une image `:X.Y.Z` sur GHCR (après approbation `prod`)
- [ ] Un push sur `develop` produit `:develop` et `:sha-xxxxxxx`
- [ ] `make deploy` sur une machine propre : schéma migré, `/ready` OK
- [ ] Un déploiement volontairement cassé revient seul à la version précédente
