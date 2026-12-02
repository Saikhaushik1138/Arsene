import os
import shutil
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
import backend.config as cfg
import backend.server as server
import backend.llm.prompts as prompts
from backend.llm.discovery import discover
from frontend.lifecycle import Backend


def test_discovery_selection_and_prompt_persistence(tmp_path, monkeypatch, qwen_model):
    shutil.copytree(cfg.ROOT / "config", tmp_path / "config", ignore=shutil.ignore_patterns("settings.json"))
    shutil.copytree(cfg.ROOT / "prompts", tmp_path / "prompts")
    model = qwen_model
    directory = model.parent
    (directory / "broken.gguf").write_bytes(b"invalid")
    (directory / "wrong.onnx").write_bytes(b"unused")
    assert sum(m["compatible"] for m in discover([str(directory)]).values()) == 1
    for mod in [cfg, server, prompts]:
        monkeypatch.setattr(mod, "ROOT", tmp_path)

    def client():
        return TestClient(server.create_app("test"), headers={"Authorization": "Bearer test"})

    with client() as api:
        assert api.post("/models/import", json={"path": str(model)}).status_code == 200
        state = api.post("/models/select", json={"path": str(model)}).json()
        assert state["selected"] == str(model)
        assert api.put("/prompt", json={"text": "Local test prompt"}).json()["text"] == "Local test prompt"
    with client() as api:
        data = api.get("/models/status").json()
        assert data["active"] == str(model) and not data["loaded"]
        assert api.get("/prompt").json()["text"] == "Local test prompt"
        assert api.post("/prompt/reset").json()["text"] == prompts.read_prompt(True)


def test_live_launcher_and_shutdown():
    try:
        backend = Backend()
    except PermissionError:
        pytest.skip("Loopback bind denied by host sandbox")
    try:
        assert backend.client.request("GET", "/health")["ready"]
        r = backend.client.request("POST", "/analysis/email", {"email": {"body": "Meeting at noon"}})
        assert r["classification"] == "SAFE"
    finally:
        backend.close()
    assert backend.process.poll() is not None


def test_outlook_file():
    from backend.parsers.mail import parse

    fixture = os.getenv("EMAIL_MSG_FIXTURE")
    if not fixture:
        pytest.skip("Set EMAIL_MSG_FIXTURE to run the Outlook file integration test")
    path = Path(fixture)
    email, count = parse(path.name, path.read_bytes())
    assert count == 1 and (email.body or email.subject or email.sender)


def test_desktop_startup_and_navigation(monkeypatch, qwen_runtime):
    pytest.importorskip("PySide6")
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from frontend.window import Window
    from time import monotonic

    app = QApplication.instance() or QApplication([])
    with TestClient(server.create_app("test"), headers={"Authorization": "Bearer test"}) as client:

        class Transport:
            def request(self, method, path, body):
                response = client.request(method, path, json=body)
                response.raise_for_status()
                return response.json()

        window = Window(Transport(), "Email Scam Detection")
        try:
            deadline = monotonic() + 10
            while window.dispatcher.calls and monotonic() < deadline:
                app.processEvents()
            assert window.settings and window.prompt.editor.toPlainText()
            assert window.nav.count() == 9
            window.analysis.body.setPlainText("Meeting tomorrow")
            window.analysis.analyze()
            while window.dispatcher.calls and monotonic() < deadline:
                app.processEvents()
            assert window.counts["SAFE"] == 1
            window.apply_settings({**window.settings, "theme": "Dark"})
            window.nav.setCurrentRow(5)
            assert window.stack.currentIndex() == 5
        finally:
            window.close()
