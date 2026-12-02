"""Local API response shapes shared by the desktop and research clients."""

from typing import Literal

from pydantic import Field
from backend.contracts import Preferences
from backend.schemas import Email, Label, Mode, Schema


class Health(Schema):
    ready: bool


class ParsedFile(Schema):
    email: Email
    count: int


class Settings(Preferences):
    name: str
    version: str
    selected: str


class ModelInfo(Schema):
    path: str
    filename: str
    size: int
    name: str
    architecture: str | None
    quantization: str | None
    context_length: int | None
    compatible: bool
    status: str


class ModelStatus(Schema):
    active: str
    selected: str
    available: bool
    loaded: str | None
    hardware: str
    warnings: list[str]
    profiles: list[str]


class RuleInfo(Schema):
    id: str
    name: str
    category: str
    group: str
    weight: int
    enabled: bool
    description: str
    rationale: str
    target: Label | None
    pattern: str | None = None


class PreviewRow(Schema):
    id: str
    subject: str
    body: str
    label: Label


class DatasetPreview(Schema):
    count: int
    distribution: dict[Label, int]
    preview: list[PreviewRow]


class Progress(Schema):
    state: Literal["idle", "running", "completed", "cancelled", "failed"]
    completed: int
    total: int
    remaining: int
    elapsed_s: float
    current_s: float
    eta_s: float | None
    experiment: str | None = None


class Attempt(Schema):
    experiment_id: str
    email_id: str
    actual: Label
    mode: Mode
    model: str | None
    quantization: str | None
    prompt: str
    profile: str
    predicted: Label | None
    load_state: Literal["cold", "warm"] | None = None
    risk_score: int | None = Field(ge=0, le=100)
    analysis_ms: float | None
    initialization_ms: float | None
    end_to_end_ms: float | None
    status: Literal["success", "failed"]
    error: str | None
    warnings: list[str] = Field(default_factory=list)


class Summary(Schema):
    binary: dict[str, float | int | None]
    multiclass: dict[str, float | None]
    per_class: dict[Label, dict[str, float | int | None]]
    matrix: list[list[int]]
    timing: dict[str, float]
    valid: int
    failed: int
    failure_rate: float | None
    abstained: int
    coverage: float | None


class ExperimentResult(Schema):
    metadata: dict
    predictions: list[Attempt]
    summary: Summary
