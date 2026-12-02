import base64
from pathlib import Path
from typing import Literal
from pydantic import Field, model_validator
from backend.config import LABELS, MAX_FILE, Problem
from backend.schemas import Label, Mode, Schema, Short
from backend.evaluation.metrics import BINARY


class FileInput(Schema):
    name: Short
    content: str = Field(max_length=4 * ((MAX_FILE + 2) // 3))
    row: int = Field(default=0, ge=0)

    def bytes(self):
        try:
            data = base64.b64decode(self.content, validate=True)
        except ValueError as exc:
            raise Problem("INVALID_FILE", "Invalid file encoding.") from exc
        if not data or len(data) > MAX_FILE:
            raise Problem("INVALID_SIZE", "Choose a nonempty file up to 4 MiB.")
        return data


class Dataset(FileInput):
    columns: dict[str, Short] = Field(default_factory=dict, max_length=16)
    labels: dict[Short, Label] = Field(default_factory=dict, max_length=100)

    @model_validator(mode="after")
    def check_dataset_name(self):
        if Path(self.name).name != self.name or "\\" in self.name or Path(self.name).suffix.lower() != ".csv":
            raise ValueError("Choose a CSV dataset.")
        return self


class Benchmark(Dataset):
    modes: list[Mode] = Field(default_factory=lambda: ["hybrid"], min_length=1, max_length=2)
    prompts: dict[Short, str] = Field(default_factory=dict, max_length=8)
    profiles: list[Short] = Field(default_factory=lambda: ["baseline"], min_length=1, max_length=8)
    binary_mapping: dict[Label, Literal["positive", "negative", "abstain"]] = Field(
        default_factory=lambda: BINARY.copy()
    )

    @model_validator(mode="after")
    def check_experiment(self):
        if set(self.binary_mapping) != set(LABELS) or not {"positive", "negative"} <= set(
            self.binary_mapping.values()
        ):
            raise ValueError("Provide a complete binary mapping with both classes")
        self.modes = list(dict.fromkeys(self.modes))
        if len(set(self.profiles)) != len(self.profiles):
            raise ValueError("Duplicate profile")
        return self


class Prompt(Schema):
    text: str = Field(max_length=16000)


class ModelPath(Schema):
    path: Short


class Preferences(Schema):
    theme: Literal["Light", "Dark"]
    default_mode: Mode
    hardware: Literal["auto", "cpu", "metal"]
    directories: list[Short] = Field(min_length=1, max_length=32)
