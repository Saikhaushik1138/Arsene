import asyncio
import base64
import time
from threading import Event
from unittest.mock import patch

import httpx
import pytest

from backend.server import create_app
from backend.service import Service


@pytest.fixture
def api(qwen_runtime):
    app = create_app("local-test")

    def request(method, path, body=None, token="local-test"):
        async def perform():
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                return await client.request(
                    method, path, json=body, headers={"Authorization": "Bearer " + token}
                )

        return asyncio.run(perform())

    return request


def dataset():
    content = b"body,label\nMeeting at noon,SAFE\nSpecial discount today,SPAM\n"
    return {"name": "sample.csv", "content": base64.b64encode(content).decode()}


def wait_for_end(api):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        status = api("GET", "/benchmark/status").json()
        if status["state"] != "running":
            return status
        time.sleep(0.005)
    pytest.fail("Benchmark did not finish.")


def test_protected_local_api(api):
    assert api("GET", "/health", token="wrong").status_code == 401
    assert api("GET", "/health").json()["ready"]
    assert api("POST", "/analysis/email", {"email": {}}).json()["error"]["code"] == "EMPTY_EMAIL"
    assert (
        api("POST", "/analysis/email", {"email": {"body": "Dinner at six?"}}).json()["classification"]
        == "SAFE"
    )


def test_complete_benchmark_with_failure_accounting(api, qwen_runtime):
    spec = dataset()
    count = api("POST", "/benchmark/validate", spec).json()["count"]
    assert api("GET", "/benchmark/results").json() == []
    # One invalid generation must remain a failure even when the rules matched.
    from types import SimpleNamespace
    qwen_runtime.side_effect = [qwen_runtime.return_value] * (count - 1) + [SimpleNamespace(stdout=b"bad")]
    assert api("POST", "/benchmark/start", spec).status_code == 200
    status = wait_for_end(api)
    assert status["completed"] == count and status["state"] == "completed"
    report, = api("GET", "/benchmark/results").json()
    assert report["metadata"]["mode"] == "hybrid"
    assert report["summary"]["valid"] == count - 1 and report["summary"]["failed"] == 1
    assert report["predictions"][-1]["error"] == "INVALID_MODEL_OUTPUT"
    assert report["predictions"][-1]["risk_score"] is None
    assert all("body" not in row for row in report["predictions"])
    assert sum(map(sum, report["summary"]["matrix"])) == count - 1


def test_cancellation_finishes_current_record(api):
    entered, release = Event(), Event()
    analyze = Service.analyze

    def delayed(self, *args):
        entered.set()
        assert release.wait(5)
        return analyze(self, *args)

    with patch.object(Service, "analyze", delayed):
        try:
            assert api("POST", "/benchmark/start", dataset()).status_code == 200
            assert entered.wait(2)
            assert api("POST", "/benchmark/start", dataset()).status_code == 409
            api("POST", "/benchmark/cancel")
        finally:
            release.set()
        final = wait_for_end(api)
    assert final["state"] == "cancelled" and final["completed"] == 1
    report = api("GET", "/benchmark/results").json()[0]
    assert report["metadata"]["unprocessed"] == final["remaining"]
