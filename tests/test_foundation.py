import socket

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from pytest_socket import SocketBlockedError


def test_public_health(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_anonymous_dashboard_redirects_to_login(client):
    response = client.get("/dashboard/")
    assert response.status_code == 302
    assert response.url == "/admin/login/?next=/dashboard/"


@pytest.mark.django_db
def test_migrated_custom_user_can_access_dashboard(client, django_user_model):
    assert connection.vendor == "postgresql"
    executor = MigrationExecutor(connection)
    assert not executor.migration_plan(executor.loader.graph.leaf_nodes())
    assert django_user_model._meta.label == "accounts.User"
    admin = django_user_model.objects.create_user(username="operator", is_staff=True)
    client.force_login(admin)
    assert client.get("/dashboard/").status_code == 200


def test_network_sockets_disabled():
    with pytest.warns(UserWarning, match="socket"), pytest.raises(SocketBlockedError):
        socket.socket()


@pytest.mark.django_db
def test_non_staff_user_denied(client, django_user_model):
    client.force_login(django_user_model.objects.create_user(username="unassigned"))
    response = client.get("/dashboard/")
    assert response.status_code == 302
    assert response.url == "/admin/login/?next=/dashboard/"
