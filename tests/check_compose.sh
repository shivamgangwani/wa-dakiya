#!/bin/sh
# Use an isolated project so cleanup never touches the developer's database.
set -eu
cd "$(dirname "$0")/.."
project="wadakiya-test-$(openssl rand -hex 6)"
compose() {
    docker compose --env-file /dev/null -p "$project" -f compose.yaml "$@"
}
export DJANGO_SECRET_KEY="$(openssl rand -hex 48)"
export PGPASSWORD="$(openssl rand -hex 32)"
export WEB_PORT=0
compose config --quiet
for key in DJANGO_SECRET_KEY PGPASSWORD; do
    if (unset "$key"; compose config --quiet 2>/dev/null); then
        echo "Missing $key was accepted" >&2
        exit 1
    fi
    if (export "$key="; compose config --quiet 2>/dev/null); then
        echo "Empty $key was accepted" >&2
        exit 1
    fi
done

trap 'compose down --volumes --rmi local' EXIT
compose up --build --wait --wait-timeout 120
check_http() {
    base="http://$(compose port proxy 80)"
    curl -fsS --retry 5 --retry-connrefused "$base/admin/login/" | grep -q 'id_username'
    curl -fsS "$base/static/admin/css/base.css" >/dev/null
    curl -fsS "$base/api/v1/health" | grep -q '"ok"'
}
check_http
export DJANGO_SUPERUSER_PASSWORD="$(openssl rand -hex 24)"
compose exec -T -e DJANGO_SUPERUSER_PASSWORD web python manage.py createsuperuser \
    --noinput --username operator --email operator@example.invalid

# Recreate containers to prove persistence beyond a process restart.
worker=$(compose ps -q worker)
compose stop worker
test "$(docker inspect -f '{{.State.ExitCode}}' "$worker")" = 0
compose down
compose up --wait --wait-timeout 120
check_http
compose restart
compose up --wait --wait-timeout 120
check_http
compose exec -T -e DJANGO_SUPERUSER_PASSWORD web python manage.py shell -c '
import os
from django.contrib.auth import authenticate
user = authenticate(username="operator", password=os.environ["DJANGO_SUPERUSER_PASSWORD"])
assert user and user.is_superuser
'
echo "Compose acceptance checks passed"
