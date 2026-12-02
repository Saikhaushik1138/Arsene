"""Run the full local rule scan before asking Qwen for a contextual verdict."""

from time import perf_counter

from backend.config import Problem
from backend.llm import completion
from backend.llm.prompts import read_prompt
from backend.schemas import Result


def analyze_email(email, rules, model_path, executable, prompt=None, profile=None):
    if not any(value.strip() if isinstance(value, str) else value for value in email.model_dump().values()):
        raise Problem("EMPTY_EMAIL", "Enter email content or metadata.")
    start = perf_counter()
    evidence = rules.predict(email)
    prediction, warnings = completion.predict_cli(
        email, evidence, model_path, executable, prompt or read_prompt(), profile
    )
    elapsed_ms = (perf_counter() - start) * 1000
    return Result(
        **prediction.model_dump(),
        mode="hybrid",
        model=model_path.name,
        matched_rule_count=len(evidence.indicators),
        analysis_time_ms=elapsed_ms,
        end_to_end_ms=elapsed_ms,
        warnings=warnings,
    )
