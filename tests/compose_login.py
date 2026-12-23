"""Exercise dashboard sessions through the isolated Compose proxy."""

import os
import secrets
import sys
from http.client import HTTPConnection
from http.cookies import SimpleCookie
from urllib.parse import urlencode, urlsplit


class Session:
    def __init__(self, base):
        self.host = urlsplit(base).netloc
        self.cookies = SimpleCookie()

    def request(self, path, expected=200, redirect=None, **fields):
        headers = {
            "Cookie": "; ".join(c.OutputString([]) for c in self.cookies.values())
        }
        body = None
        if fields:
            fields["csrfmiddlewaretoken"] = self.cookies["csrftoken"].value
            body = urlencode(fields)
            headers["Content-Type"] = "application/x-www-form-urlencoded"

        connection = HTTPConnection(self.host, timeout=10)
        try:
            method = "POST" if fields else "GET"
            connection.request(method, path, body, headers)
            with connection.getresponse() as response:
                assert response.status == expected, (method, path, response.status)
                if redirect:
                    assert response.getheader("Location") == redirect
                for cookie in response.headers.get_all("Set-Cookie", []):
                    self.cookies.load(cookie)
                return response.read()
        finally:
            connection.close()

    def login(self, username, password):
        self.request("/login/")
        self.request(
            "/login/", 302, "/dashboard/", username=username, password=password
        )
        return self.request("/dashboard/")


if __name__ == "__main__":
    operator = Session(sys.argv[1])
    operator.login("operator", os.environ["DJANGO_SUPERUSER_PASSWORD"])
    settings = "/dashboard/settings/"
    operator.request(
        "/dashboard/credentials/", 302, settings, token=secrets.token_hex(24)
    )

    agent = Session(sys.argv[1])
    dashboard = agent.login("agent", os.environ["AGENT_PASSWORD"])
    assert b"Agent" in dashboard
    agent.request("/dashboard/settings/", 403)
    agent.request("/dashboard/credentials/", 403, token=secrets.token_hex(24))

    operator.request(settings, 302, settings, timezone="Asia/Kolkata")
