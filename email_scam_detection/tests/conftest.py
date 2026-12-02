import json
import struct
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from backend.config import config


@pytest.fixture
def qwen_model(tmp_path):
    """A metadata-only GGUF for discovery and selection tests."""
    def string(value):
        raw = value.encode()
        return struct.pack("<Q", len(raw)) + raw

    fields = {"general.name": "Qwen3 4B Instruct 2507", "general.architecture": "qwen3"}
    path = tmp_path / "weights" / "test.gguf"
    path.parent.mkdir()
    path.write_bytes(
        b"GGUF" + struct.pack("<IQQ", 3, 1, len(fields))
        + b"".join(string(k) + struct.pack("<I", 8) + string(v) for k, v in fields.items())
        + b"fixture padding"
    )
    return path


@pytest.fixture
def qwen_runtime(monkeypatch, tmp_path, qwen_model):
    """Substitute the inference process while exercising the real analyzer and validation."""
    from backend.llm import completion

    monkeypatch.setattr("backend.service.ROOT", tmp_path / "project")
    executable = tmp_path / "Arsene.app/Contents/Resources/llama-completion"
    executable.parent.mkdir(parents=True)
    executable.touch(mode=0o700)
    monkeypatch.setattr("backend.service.settings", lambda: {
        **config("app"), "directories": [str(qwen_model.parent)], "selected": str(qwen_model),
    })
    reply = {"classification": "SAFE", "risk_score": 7, "explanation": "Routine correspondence."}
    run = Mock(return_value=SimpleNamespace(stdout=json.dumps(reply).encode()))
    monkeypatch.setattr(completion, "subprocess", SimpleNamespace(
        run=run, CalledProcessError=completion.subprocess.CalledProcessError,
        TimeoutExpired=completion.subprocess.TimeoutExpired,
    ))
    return run
