#!/bin/sh
set -eu
# Run against the disposable waitlify12 project only.
export RELEASE_IMAGE=waitlify-smoke RUNTIME_ENV=.env.example POSTGRES_PASSWORD=disposable
docker compose -f compose.release.yml config -q
docker run --rm -e DJANGO_PRODUCTION=True -e DJANGO_SECRET_KEY="$(openssl rand -hex 40)" \
  -e DJANGO_ALLOWED_HOSTS=app.example.org -e DJANGO_FRONTEND_URL=https://app.example.org \
  -e CAMPAIGN_ZONE=pages.example.net -e EMAIL_USE_TLS=True \
  -e DATABASE_URL=postgresql://postgres@db/postgres waitlify-smoke python manage.py check --deploy
docker compose -p waitlify12 -f compose.smoke.yml exec -T api python manage.py check_backlog
docker run --rm -i caddy:2-alpine caddy validate --config - --adapter caddyfile < Caddyfile
# Use only the container's ephemeral CA. Never install it on the runner.
config=$(mktemp)
trap 'if [ -n "${edge:-}" ]; then docker stop "$edge" >/dev/null; fi; rm -f "$config"' EXIT
sed 's/^[[:space:]]*tls {$/    tls internal {/' Caddyfile > "$config"
edge=$(docker run --rm -d --network waitlify12_default -p 127.0.0.1:58443:443 \
  -v "$config:/etc/caddy/Caddyfile:ro" caddy:2-alpine)
curl -4kfsS --retry 6 --retry-all-errors --retry-delay 1 https://localhost:58443/api/ready/ | grep '"ok"'
test "$(curl -4ksS -H 'Host: unrelated.example.org' -o /dev/null -w '%{http_code}' https://localhost:58443/)" = 421
