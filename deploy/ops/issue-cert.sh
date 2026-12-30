#!/usr/bin/env bash
# Issue / renew a Let's Encrypt certificate and install it for nginx (deploy/certs/{fullchain,privkey}.pem).
#   ./deploy/ops/issue-cert.sh example.com [www.example.com ...]    # needs LE_EMAIL in the environment
# First run: nginx must be serving port 80 (HTTP config is fine). Afterwards set NGINX_CONF=./deploy/nginx/nginx.tls.conf,
# `docker compose up -d nginx`, then ENABLE_HSTS=true and SECURE_HSTS_SECONDS=31536000. Renew from cron (e.g. twice a day).
set -euo pipefail
cd "$(dirname "$0")/../.."
[ $# -ge 1 ] || { echo "usage: LE_EMAIL=you@example.com $0 domain [alt-domain ...]" >&2; exit 1; }
: "${LE_EMAIL:?set LE_EMAIL (expiry notices go there)}"
DOMAIN="$1"; ARGS=(); for d in "$@"; do ARGS+=(-d "$d"); done
VOL="$(docker compose config --volumes | grep -x acme | head -1)"; PROJECT="$(docker compose config --format json | python3 -c 'import json,sys;print(json.load(sys.stdin)["name"])')"
mkdir -p deploy/certs deploy/letsencrypt
printf '*\n' > deploy/letsencrypt/.gitignore
docker run --rm \
  -v "${PROJECT}_${VOL}:/var/www/acme" -v "$PWD/deploy/letsencrypt:/etc/letsencrypt" \
  certbot/certbot certonly --webroot -w /var/www/acme "${ARGS[@]}" \
  --email "$LE_EMAIL" --agree-tos --no-eff-email --keep-until-expiring --non-interactive
install -m 644 "deploy/letsencrypt/live/${DOMAIN}/fullchain.pem" deploy/certs/fullchain.pem
install -m 600 "deploy/letsencrypt/live/${DOMAIN}/privkey.pem"   deploy/certs/privkey.pem
docker compose exec -T nginx nginx -t && docker compose exec -T nginx nginx -s reload || echo "nginx not running yet; certificate saved."
