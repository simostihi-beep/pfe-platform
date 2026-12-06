#!/usr/bin/env bash
# Déploiement manuel d'une image GHCR sur cette machine (plan §6.1).
#
#   scripts/deploy.sh <staging|prod> <tag>      ex. scripts/deploy.sh staging develop
#
# Étapes : pull de l'image -> migrations + démarrage -> smoke test sur /ready.
# Si le smoke test échoue, la version précédente est redéployée (rollback).
set -euo pipefail

usage() {
  echo "Usage : $0 <staging|prod> <tag>   (ex. $0 prod 1.0.0)" >&2
  exit 2
}

[[ $# -eq 2 ]] || usage
ENV_NAME=$1
TAG=$2
[[ $ENV_NAME == staging || $ENV_NAME == prod ]] || usage
[[ $TAG =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Tag invalide : $TAG" >&2; exit 2; }

cd "$(dirname "$0")/.."

ENV_FILE=".env.${ENV_NAME}"
PROJECT="pfe-${ENV_NAME}"
STATE_DIR=".deploy"
STATE_FILE="${STATE_DIR}/${ENV_NAME}.tag"
READY_RETRIES=${READY_RETRIES:-30}
READY_DELAY=${READY_DELAY:-2}

[[ -f $ENV_FILE ]] || {
  echo "Fichier $ENV_FILE introuvable : cp .env.prod.example $ENV_FILE puis le compléter" >&2
  exit 1
}

# Port publié par l'API pour cet environnement
APP_PORT=$(grep -E '^APP_PORT=' "$ENV_FILE" | tail -1 | cut -d= -f2 || true)
APP_PORT=${APP_PORT:-8000}
export ENV_FILE

compose() {
  docker compose -p "$PROJECT" -f docker-compose.prod.yml --env-file "$ENV_FILE" "$@"
}

log() { echo "[deploy:${ENV_NAME}] $*"; }

wait_ready() {
  local url="http://localhost:${APP_PORT}/ready"
  for ((i = 1; i <= READY_RETRIES; i++)); do
    if curl -fsS --max-time 3 "$url" >/dev/null 2>&1; then
      return 0
    fi
    sleep "$READY_DELAY"
  done
  return 1
}

start() {
  IMAGE_TAG=$1 compose pull --quiet api migrate
  IMAGE_TAG=$1 compose up -d --remove-orphans
}

PREVIOUS=""
[[ -f $STATE_FILE ]] && PREVIOUS=$(<"$STATE_FILE")

log "déploiement de l'image :${TAG} (version actuelle : ${PREVIOUS:-aucune})"
if start "$TAG" && wait_ready; then
  mkdir -p "$STATE_DIR"
  echo "$TAG" >"$STATE_FILE"
  log "OK : :${TAG} est en ligne sur http://localhost:${APP_PORT}"
  exit 0
fi

log "ÉCHEC : /ready ne répond pas, derniers logs :"
IMAGE_TAG=$TAG compose logs --tail=40 migrate api || true

if [[ -n $PREVIOUS && $PREVIOUS != "$TAG" ]]; then
  log "rollback vers :${PREVIOUS}"
  if start "$PREVIOUS" && wait_ready; then
    log "rollback réussi, :${PREVIOUS} est de nouveau en ligne"
  else
    log "rollback en échec : intervention manuelle requise"
  fi
fi
exit 1
