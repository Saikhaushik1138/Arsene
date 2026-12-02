import hashlib
from pathlib import Path
from threading import Lock

from backend.config import ROOT, Problem, config, settings
from backend.detection.analyzer import analyze_email
from backend.detection.rules import Rules
from backend.llm.discovery import BUNDLED_MODEL, discover


class Service:
    def __init__(self):
        self.settings = settings()
        self.model_config = config("model")
        self.rules = Rules()
        self.models = discover(self.settings["directories"])
        selected = self.settings["selected"]
        old_model = ROOT / "models" / "Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
        if selected in {old_model.name, str(old_model.relative_to(ROOT)), str(old_model)}:
            if str(old_model) in self.models:
                selected = str(old_model)
            elif str(BUNDLED_MODEL) in self.models:
                selected = str(BUNDLED_MODEL)
        # Migrate a saved Llama selection to the first compatible local Qwen.
        if self.models.get(selected, {}).get("architecture") == "llama":
            selected = ""
        candidates = sorted(path for path, item in self.models.items() if item["compatible"])
        self.active = selected or (candidates[0] if candidates else "")
        self.settings["selected"] = self.active
        self.executable = ROOT.parent / "Arsene.app" / "Contents" / "Resources" / "llama-completion"
        self.lock = Lock()
        self.hashes = {}

    def model_hash(self):
        path = Path(self.active)
        if not self.active or not path.is_file():
            return None
        stat = path.stat()
        key = (path, stat.st_size, stat.st_mtime_ns, stat.st_ino)
        if key not in self.hashes:
            with path.open("rb") as stream:
                self.hashes[key] = hashlib.file_digest(stream, "sha256").hexdigest()
        return self.hashes[key]

    def analyze(self, email, mode="hybrid", prompt=None, profile="baseline"):
        if mode not in ("hybrid", "rule_based", "llm"):
            raise Problem("INVALID_MODE", "Choose the combined Qwen and rules analyzer.")
        if profile not in self.model_config["profiles"]:
            raise Problem("INVALID_PROFILE", "Unknown configuration profile.")
        model = self.models.get(self.active)
        if model and not model["compatible"]:
            raise Problem("UNSUPPORTED_MODEL", "Select a local Qwen3 Instruct GGUF.")
        if self.active and not model:
            raise Problem("MODEL_NOT_FOUND", "The selected Qwen model is unavailable.")
        params = {
            **self.model_config["profiles"][profile],
            "context_length": self.model_config["context_length"],
            "seed": self.model_config["seed"],
        }
        with self.lock:
            return analyze_email(email, self.rules, Path(self.active), self.executable, prompt, params)
