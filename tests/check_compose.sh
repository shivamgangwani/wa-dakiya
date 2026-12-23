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
export CREDENTIAL_KEY="$(openssl rand -hex 32)"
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
# No route to the provider from either application container.
for service in web worker; do
    network=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.NetworkID}}{{end}}' "$(compose ps -q "$service")")
    test "$(docker network inspect -f '{{.Internal}}' "$network")" = true
done
check_http() {
    base="http://$(compose port proxy 80)"
    curl -fsS --retry 5 --retry-connrefused "$base/admin/login/" | grep -q 'id_username'
    curl -fsS "$base/static/admin/css/base.css" >/dev/null
    curl -fsS "$base/api/v1/health" | grep -q '"ok"'
}
check_http
demo_ids() {
    compose exec -T web python manage.py shell -v 0 -c '
from connections.models import BusinessAccount, Credential, PhoneNumber
from contacts.models import ConsentRecord, Contact
from messaging.models import Message
from templates.models import TemplateVersion

account = BusinessAccount.objects.get()
sender = PhoneNumber.objects.get()
contact = Contact.objects.get()
consent = ConsentRecord.objects.get()
template = TemplateVersion.objects.get()
assert account.mode == "mock" and sender.account == account
assert sender.phone == "+12025550100" and sender.public_id == "num_demo"
assert contact.phone == "+12025550123" and consent.contact == contact and consent.granted
assert template.name == "order_dispatched" and template.locale == "en"
assert not Credential.objects.exists() and not Message.objects.exists()
print(account.pk, sender.pk, contact.pk, consent.pk, template.pk)
'
}
compose exec -T web python manage.py seed_demo
first_ids=$(demo_ids)
compose exec -T web python manage.py seed_demo
second_ids=$(demo_ids)
test "$first_ids" = "$second_ids"

compose exec -T web python manage.py shell -v 0 -c '
from contacts.models import Contact
Contact.objects.create(phone="+12025550124")
'
token=$(compose exec -T web python manage.py issue_api_key demo \
    --scope messages:send --scope messages:read)
messages() {
    API_TOKEN="$token" python3 tests/compose_send.py "$base" "$@"
}
receipt_id=$(messages success)
success_id=$receipt_id
messages success "$receipt_id"
compose exec -T -e RECEIPT_ID="$receipt_id" web python manage.py shell -v 0 -c '
import os
from developers.models import IdempotencyRecord
from messaging.models import Message, MessageAttempt, MessageStatusEvent

message = Message.objects.get()
assert str(message.pk) == os.environ["RECEIPT_ID"]
assert message.parameters == {"reference": "1234"}
assert IdempotencyRecord.objects.count() == 1
assert MessageAttempt.objects.get().message_id == message.pk
assert MessageStatusEvent.objects.get(status="delivered").message_id == message.pk
'

export DJANGO_SUPERUSER_PASSWORD="$(openssl rand -hex 24)"
compose exec -T -e DJANGO_SUPERUSER_PASSWORD web python manage.py createsuperuser \
    --noinput --username operator --email operator@example.invalid

# Recreate containers to prove persistence beyond a process restart.
worker=$(compose ps -q worker)
compose stop worker
test "$(docker inspect -f '{{.State.ExitCode}}' "$worker")" = 0
for scenario in rejection duplicate reversed; do
    receipt_id=$(messages "$scenario")
    compose exec -T web python manage.py runworker --once --scenario "$scenario"
    messages "$scenario" "$receipt_id"
done
compose down
compose up --wait --wait-timeout 120
check_http
compose restart
compose up --wait --wait-timeout 120
check_http
messages success "$success_id"
unset token
compose exec -T -e DJANGO_SUPERUSER_PASSWORD web python manage.py shell -c '
import os
from django.contrib.auth import authenticate
user = authenticate(username="operator", password=os.environ["DJANGO_SUPERUSER_PASSWORD"])
assert user and user.is_superuser
'
export AGENT_PASSWORD="$(openssl rand -hex 24)"
compose exec -T -e AGENT_PASSWORD web python manage.py shell -c '
import os
from accounts.models import User
from accounts.services import grant_role
operator = User.objects.get(username="operator")
agent = User.objects.create_user(username="agent", password=os.environ["AGENT_PASSWORD"])
assert not agent.is_staff and not agent.is_superuser
grant_role(actor=operator, user=agent, role="agent")
'
python3 tests/compose_login.py "$base"
compose exec -T web python manage.py shell -c '
from accounts.models import AuditEvent, BusinessSettings, User
operator = User.objects.get(username="operator")
assert BusinessSettings.objects.get().timezone == "Asia/Kolkata"
assert AuditEvent.objects.get(action="timezone.changed").actor == operator
assert AuditEvent.objects.get(action="credential.changed").actor == operator
assert list(User.objects.get(username="agent").grants.values_list("role", flat=True)) == ["agent"]
'
echo "Compose acceptance checks passed"
