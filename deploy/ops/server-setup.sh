#!/usr/bin/env bash
# One-time server preparation for cars.karimiaccessory.ir: writes /opt/cars/.env (fresh secrets, never printed) and the compose override
# that joins Nginx Proxy Manager's network. Run on the server:  bash deploy/ops/server-setup.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
DOMAIN="${DOMAIN:-cars.karimiaccessory.ir}"
if [ ! -f .env ]; then
  cp .env.example .env
  gen() { python3 -c "import secrets;print(secrets.token_urlsafe($1))"; }
  set_kv() { if grep -q "^$1=" .env; then sed -i "s|^$1=.*|$1=$2|" .env; else echo "$1=$2" >> .env; fi; }
  set_kv APP_ENV production
  set_kv DJANGO_DEBUG false
  set_kv DJANGO_SECRET_KEY "$(gen 64)"
  set_kv POSTGRES_PASSWORD "$(gen 24)"
  set_kv REDIS_PASSWORD "$(gen 24)"
  set_kv DJANGO_ALLOWED_HOSTS "$DOMAIN,localhost,127.0.0.1,backend"
  set_kv CORS_ALLOWED_ORIGINS "https://$DOMAIN"
  set_kv CSRF_TRUSTED_ORIGINS "https://$DOMAIN"
  set_kv FRONTEND_URL "https://$DOMAIN"
  set_kv BIND_ADDR 127.0.0.1
  set_kv HTTP_PORT 8081
  set_kv HTTPS_PORT 8444
  set_kv NGINX_CONF ./deploy/nginx/nginx.conf
  set_kv SECURE_COOKIES true
  set_kv MFA_ENFORCED true
  set_kv OTP_DEBUG_RETURN false
  set_kv PAYMENT_SANDBOX_ALLOWED false
  chmod 600 .env
fi
cat > docker-compose.server.yml <<'YML'
# Server-specific override: puts the stack's nginx on Nginx Proxy Manager's network so NPM reaches it as cars-nginx:80.
services:
  nginx:
    container_name: x
    networks: [default, npm_default]
networks:
  npm_default:
    external: true
YML
echo "--- .env (secrets hidden)"
grep -vE 'PASSWORD|SECRET|API_KEY|MERCHANT|^#|^$' .env
