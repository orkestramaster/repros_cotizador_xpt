#!/usr/bin/env bash
# Script de despliegue para el droplet de DigitalOcean (Ubuntu).
# Ejecútalo DENTRO del servidor, en la carpeta del proyecto (con .env presente).
set -euo pipefail

echo "==> Verificando Docker..."
if ! command -v docker >/dev/null 2>&1; then
  echo "Instalando Docker..."
  curl -fsSL https://get.docker.com | sh
fi

echo "==> Verificando Docker Compose plugin..."
if ! docker compose version >/dev/null 2>&1; then
  apt-get update && apt-get install -y docker-compose-plugin
fi

echo "==> Abriendo puertos 80 y 443 en el firewall (si ufw está activo)..."
if command -v ufw >/dev/null 2>&1; then
  ufw allow 80/tcp  || true
  ufw allow 443/tcp || true
fi

if [ ! -f .env ]; then
  echo "ERROR: falta el archivo .env en esta carpeta." >&2
  exit 1
fi

echo "==> Construyendo y levantando contenedores..."
docker compose up -d --build

echo "==> Estado:"
docker compose ps

echo
echo "Listo. Comprueba en unos segundos:"
echo "  curl -s https://206-189-224-33.nip.io/health"
echo "(La primera vez Caddy tarda ~30s en emitir el certificado Let's Encrypt.)"
