import json
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from backend import responses
from backend.config import ROOT, Problem, atomic_write, config
from backend.contracts import Benchmark, Dataset, FileInput, ModelPath, Preferences, Prompt
from backend.evaluation.dataset import load_dataset
from backend.evaluation.runner import Runner
from backend.llm.discovery import discover, inspect
from backend.llm.prompts import read_prompt, save_prompt
from backend.parsers.mail import parse
from backend.schemas import Analysis, Result
from backend.service import Service


def error(code, message, status):
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


def create_app(token):
    if not token:
        raise ValueError("Missing session token")
    service = Service()
    runner = Runner(service)
    settings_lock = Lock()

    @asynccontextmanager
    async def lifespan(app):
        yield
        runner.cancel.set()
        if runner.thread:
            runner.thread.join()

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)

    @app.middleware("http")
    async def authorize(request: Request, call_next):
        provided = request.headers.get("authorization", "").encode()
        if not secrets.compare_digest(provided, ("Bearer " + token).encode()):
            return error("UNAUTHORIZED", "Invalid local session token.", 401)
        if request.method in {"POST", "PUT"}:
            size = request.headers.get("content-length", "0")
            if (
                len(size) > 10
                or not size.isascii()
                or not size.isdecimal()
                or int(size) > 6 * 1024**2
                or "transfer-encoding" in request.headers
            ):
                return error("FILE_TOO_LARGE", "Request exceeds the local upload limit.", 413)
        return await call_next(request)

    @app.exception_handler(Problem)
    async def problem(request, exc):
        return error(exc.code, str(exc), exc.status)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return error("INVALID_REQUEST", "Check the request fields, types and input limits.", 422)

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        return error("HTTP_ERROR", "Unknown endpoint or unsupported request.", exc.status_code)

    @app.exception_handler(Exception)
    async def unexpected(request, exc):
        return error(
            "LOCAL_ERROR", "The local operation failed. Check configuration and file permissions.", 500
        )

    @app.get("/health", response_model=responses.Health)
    def health():
        return {"ready": True}

    @app.post("/analysis/email", response_model=Result)
    def analyze(req: Analysis):
        return service.analyze(req.email, req.mode)

    @app.post("/analysis/file", response_model=responses.ParsedFile)
    def file(req: FileInput):
        email, count = parse(req.name, req.bytes(), req.row)
        return {"email": email, "count": count}

    def persist(changes):
        with settings_lock:
            updated = {**service.settings, **changes}
            atomic_write(ROOT / "config/settings.json", json.dumps(updated, indent=2))
            service.settings = updated
        return updated

    @app.get("/settings", response_model=responses.Settings)
    def settings():
        return service.settings

    @app.put("/settings", response_model=responses.Settings)
    def update(req: Preferences):
        for directory in req.directories:
            if ".." in Path(directory).parts or not (ROOT / directory).is_dir():
                raise Problem("INVALID_DIRECTORY", "Choose existing model directories.")
        updated = persist({**req.model_dump(), "hardware": "cpu"})
        refresh()
        return updated

    @app.post("/settings/reset", response_model=responses.Settings)
    def reset_settings():
        updated = persist(config("app"))
        refresh()
        return updated

    @app.get("/models", response_model=list[responses.ModelInfo])
    def models():
        return list(service.models.values())

    @app.post("/models/refresh", response_model=list[responses.ModelInfo])
    def refresh():
        service.models = discover(service.settings["directories"])
        return models()

    @app.post("/models/import", response_model=list[responses.ModelInfo])
    def import_model(req: ModelPath):
        path = Path(req.path)
        if not path.is_absolute() or ".." in path.parts or path.is_symlink() or not path.is_file():
            raise Problem("INVALID_FILE", "Choose an existing local model file.")
        if not inspect(path)["compatible"]:
            raise Problem("UNSUPPORTED_MODEL", "Expected a compatible Qwen3 Instruct GGUF.")
        dirs = list(dict.fromkeys(service.settings["directories"] + [str(path.resolve().parent)]))
        persist({"directories": dirs})
        return refresh()

    @app.post("/models/select", response_model=responses.ModelStatus)
    def select(req: ModelPath):
        if not service.models.get(req.path, {}).get("compatible"):
            raise Problem("UNSUPPORTED_MODEL", "Choose a compatible discovered model.")
        persist({"selected": req.path})
        return status()

    @app.get("/models/status", response_model=responses.ModelStatus)
    def status():
        return dict(
            active=service.active,
            selected=service.settings["selected"],
            available=bool(service.models.get(service.active, {}).get("compatible")),
            loaded=None,
            hardware="CPU",
            warnings=[],
            profiles=list(service.model_config["profiles"]),
        )

    @app.get("/prompt", response_model=Prompt)
    def prompt():
        return {"text": read_prompt()}

    @app.put("/prompt", response_model=Prompt)
    def update_prompt(req: Prompt):
        return {"text": save_prompt(req.text)}

    @app.post("/prompt/reset", response_model=Prompt)
    def reset_prompt():
        return {"text": save_prompt(read_prompt(True))}

    @app.get("/rules", response_model=list[responses.RuleInfo])
    def rules():
        return service.rules.definitions

    @app.post("/benchmark/validate", response_model=responses.DatasetPreview)
    def validate(req: Dataset):
        records, distribution = load_dataset(req.bytes(), req.columns, req.labels)
        return dict(
            count=len(records),
            distribution=distribution,
            preview=[
                dict(id=i, subject=e.subject, body=e.body[:160], label=truth) for i, e, truth in records[:8]
            ],
        )

    @app.post("/benchmark/start", response_model=responses.Progress)
    def start(req: Benchmark):
        runner.start(req)
        return runner.status()

    @app.get("/benchmark/status", response_model=responses.Progress)
    def progress():
        return runner.status()

    @app.post("/benchmark/cancel", response_model=responses.Progress)
    def cancel():
        runner.cancel.set()
        return runner.status()

    @app.get("/benchmark/results", response_model=list[responses.ExperimentResult])
    def results():
        with runner.guard:
            return list(runner.results)

    return app
