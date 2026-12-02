from datetime import datetime, timezone
from hashlib import sha256
from itertools import product
from threading import Event, Lock, Thread
from time import perf_counter
from uuid import uuid4
import platform

from backend.config import Problem
from backend.llm.prompts import read_prompt, validate_prompt
from .dataset import load_dataset
from .metrics import summarize


class Runner:
    def __init__(self, service):
        self.service = service
        self.guard = Lock()
        self.cancel = Event()
        self.thread = None
        self.state = {"state": "idle", "completed": 0, "total": 0}
        self.results = []
        self.started = self.finished = self.current = None

    def status(self):
        with self.guard:
            s = self.state.copy()
            elapsed = (self.finished or perf_counter()) - self.started if self.started else 0
            remaining = s["total"] - s["completed"]
            return dict(
                **s,
                elapsed_s=elapsed,
                remaining=remaining,
                current_s=perf_counter() - self.current if self.current else 0,
                eta_s=elapsed * remaining / s["completed"] if s["completed"] and not self.finished else None,
            )

    def start(self, spec):
        data = spec.bytes()
        records, _ = load_dataset(data, spec.columns, spec.labels)
        configs = self.service.model_config["profiles"]
        if set(spec.profiles) - configs.keys():
            raise Problem("INVALID_PROFILE", "Unknown configuration profile.")
        prompts = spec.prompts or {"current": read_prompt()}
        experiments = [
            (name, profile, validate_prompt(prompt))
            for (name, prompt), profile in product(prompts.items(), spec.profiles)
        ]
        if len(records) * len(experiments) > 100000:
            raise Problem("EXPERIMENT_LIMIT", "Limit a run to 100,000 prediction attempts.")
        with self.guard:
            if self.thread and self.thread.is_alive():
                raise Problem("BENCHMARK_BUSY", "A benchmark is running.", 409)
            self.cancel.clear()
            self.started, self.finished = perf_counter(), None
            self.results = []
            self.state = dict(state="running", completed=0, total=len(records) * len(experiments))
            self.thread = Thread(
                target=self.run, args=(records, experiments, spec, sha256(data).hexdigest()), daemon=True
            )
            self.thread.start()

    def run(self, records, experiments, spec, dataset_hash):
        service = self.service
        try:
            for pname, profile, prompt in experiments:
                if self.cancel.is_set():
                    break
                eid = uuid4().hex
                start = perf_counter()
                model = service.models.get(service.active, {})
                metadata = dict(
                    experiment_id=eid,
                    mode="hybrid",
                    profile=profile,
                    prompt=pname,
                    model=model.get("filename"),
                    architecture=model.get("architecture"),
                    quantization=model.get("quantization"),
                    model_sha256=service.model_hash() if model else None,
                    app_version=service.settings["version"],
                    python=platform.python_version(),
                    runtime="llama-completion",
                    dataset_sha256=dataset_hash,
                    dataset_size=len(records),
                    columns=spec.columns,
                    labels=spec.labels,
                    binary_mapping=spec.binary_mapping,
                    prompt_sha256=sha256(prompt.encode()).hexdigest(),
                    rules_sha256=service.rules.config_hash,
                    thresholds_sha256=service.rules.thresholds_hash,
                    settings={
                        **service.model_config["profiles"][profile],
                        "context_length": service.model_config["context_length"],
                        "seed": service.model_config["seed"],
                    },
                    date=datetime.now(timezone.utc).isoformat(),
                    timing="Rule evaluation and Qwen inference including model startup, in milliseconds.",
                )
                rows = []
                for rid, email, actual in records:
                    if self.cancel.is_set():
                        break
                    with self.guard:
                        self.state["experiment"] = f"Qwen with rule evidence / {pname} / {profile}"
                        self.current = perf_counter()
                    row = dict(
                        experiment_id=eid,
                        email_id=rid,
                        actual=actual,
                        mode="hybrid",
                        model=metadata["model"],
                        quantization=metadata["quantization"],
                        prompt=pname,
                        profile=profile,
                        predicted=None,
                        risk_score=None,
                        analysis_ms=None,
                        initialization_ms=None,
                        end_to_end_ms=None,
                        error=None,
                    )
                    try:
                        result = service.analyze(email, "hybrid", prompt, profile)
                        row.update(
                            status="success",
                            predicted=result.classification,
                            risk_score=result.risk_score,
                            analysis_ms=result.analysis_time_ms,
                            initialization_ms=result.initialization_ms,
                            end_to_end_ms=result.end_to_end_ms,
                            warnings=result.warnings,
                            load_state="cold",
                        )
                    except Problem as exc:
                        row.update(status="failed", error=exc.code)
                    except Exception:
                        # Keep remaining records evaluable and avoid retaining sensitive exception text.
                        row.update(status="failed", error="ANALYSIS_FAILURE")
                    rows.append(row)
                    with self.guard:
                        self.state["completed"] += 1
                        self.current = None
                metadata.update(
                    duration_s=perf_counter() - start,
                    hardware="CPU",
                    attempted=len(rows),
                    unprocessed=len(records) - len(rows),
                )
                result = dict(
                    metadata=metadata, predictions=rows, summary=summarize(rows, spec.binary_mapping)
                )
                with self.guard:
                    self.results.append(result)
            final = "cancelled" if self.cancel.is_set() else "completed"
        except Exception:
            final = "failed"
        finally:
            with self.guard:
                self.finished, self.current = perf_counter(), None
                self.state["state"] = final
                for experiment in self.results:
                    experiment["metadata"]["benchmark_duration_s"] = self.finished - self.started
