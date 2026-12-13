#!/usr/bin/env bash
set -euo pipefail

REPO_URL="https://github.com/frechalexander-wq/manager.git"
INSTALL_DIR="${INSTALL_DIR:-/opt/netscope}"
MODE="${1:-full}" # "full" (mit Greenbone) oder "lite" (ohne Greenbone)

echo "==> [1/5] Systempakete prüfen & installieren"
sudo apt-get update -qq
sudo apt-get install -y -qq git curl ca-certificates make openssl

echo "==> [2/5] Docker & Docker Compose prüfen"
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER"
fi

# Verhindert Abbruch durch newgrp: nutzt sudo, falls aktuelle Shell noch nicht in der docker-Gruppe ist
if docker info >/dev/null 2>&1; then
  DOCKER_CMD="docker"
else
  DOCKER_CMD="sudo docker"
fi

echo "==> [3/5] Repository klonen oder aktualisieren (${REPO_URL})"
if [ -d "${INSTALL_DIR}/.git" ]; then
  git -C "${INSTALL_DIR}" pull --ff-only
else
  sudo mkdir -p "${INSTALL_DIR}"
  sudo chown -R "$USER:$USER" "${INSTALL_DIR}"
  git clone "${REPO_URL}" "${INSTALL_DIR}"
fi

# Erkennt automatisch, ob docker-compose.yml im Root oder im Unterordner netscope/ liegt
if [ -f "${INSTALL_DIR}/docker-compose.yml" ]; then
  APP_DIR="${INSTALL_DIR}"
elif [ -f "${INSTALL_DIR}/netscope/docker-compose.yml" ]; then
  APP_DIR="${INSTALL_DIR}/netscope"
else
  echo "FEHLER: Keine docker-compose.yml in ${INSTALL_DIR} oder ${INSTALL_DIR}/netscope gefunden."
  echo "Aktueller Inhalt von ${INSTALL_DIR}:"
  ls -la "${INSTALL_DIR}"
  exit 1
fi

cd "${APP_DIR}"
echo "==> Projektverzeichnis erkannt: ${APP_DIR}"

echo "==> [4/5] .env anlegen & Secrets generieren"
if [ ! -f ".env" ]; then
  cp .env.example .env
  SECRET_KEY="$(openssl rand -hex 32)"
  MASTER_KEY="$(openssl rand -hex 32)"
  PG_PASS="$(openssl rand -hex 16)"

  sed -i "s|^SECRET_KEY=change-me-session-signing$|SECRET_KEY=${SECRET_KEY}|" .env
  sed -i "s|^MASTER_KEY=change-me-aes256-secret-store$|MASTER_KEY=${MASTER_KEY}|" .env
  sed -i "s|^POSTGRES_PASSWORD=change-me$|POSTGRES_PASSWORD=${PG_PASS}|" .env

  echo "    -> .env erstellt und SECRET_KEY, MASTER_KEY sowie POSTGRES_PASSWORD gesetzt."
  echo "    -> HINWEIS: Falls Keycloak noch nicht konfiguriert ist, setze in .env 'OIDC_ENABLED=false' oder trage OIDC_CLIENT_SECRET ein."
else
  echo "    -> Bestehende .env bleibt unverändert."
fi

if [ -d "scripts" ]; then
  chmod +x scripts/*.sh 2>/dev/null || true
fi

echo "==> [5/5] NetScope-Stack starten (Modus: ${MODE})"
if [ "${MODE}" = "lite" ]; then
  ${DOCKER_CMD} compose -f docker-compose.yml -f docker-compose.lite.yml up -d --build
else
  ${DOCKER_CMD} compose --profile full up -d --build
fi

echo ""
echo "==> Fertig! Status der Container:"
${DOCKER_CMD} compose ps
