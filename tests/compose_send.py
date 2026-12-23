"""Exercise concurrent direct submissions through the isolated Compose proxy."""

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
from threading import Barrier
from urllib.parse import urlsplit

DISPATCH = {
    "sender": "num_demo",
    "to": "+12025550123",
    "template": "order_dispatched",
    "language": "en",
    "parameters": {"reference": "1234"},
    "priority": "normal",
    "expires_in": 172800,
}


def submit(payload, expected, key="dispatch-1234", barrier=None):
    headers = {
        "Authorization": f"Bearer {os.environ['API_TOKEN']}",
        "Content-Type": "application/json",
        "Idempotency-Key": key,
    }
    with closing(HTTPConnection(urlsplit(sys.argv[1]).netloc, timeout=10)) as conn:
        conn.connect()
        if barrier:
            barrier.wait(timeout=10)
        conn.request("POST", "/api/v1/messages", json.dumps(payload), headers)
        with conn.getresponse() as response:
            assert response.status == expected, (expected, response.status)
            return json.load(response)


if __name__ == "__main__":
    barrier = Barrier(2)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(submit, DISPATCH, 202, barrier=barrier)
        reordered = dict(reversed(list(DISPATCH.items())))
        second = pool.submit(submit, reordered, 202, barrier=barrier)
        receipt = first.result()
        assert receipt == second.result()
    assert receipt["status"] == "queued"
    assert {"created_at", "scheduled_at"} <= receipt.keys()
    submit(dict(DISPATCH, parameters={"reference": "1235"}), 409)
    submit(dict(DISPATCH, to="+12025550124"), 403, key="no-consent")
    print(receipt["id"])
