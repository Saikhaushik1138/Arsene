from backend.config import ROOT, Problem, atomic_write


def validate_prompt(text):
    if not text.strip() or len(text) > 16000:
        raise Problem("INVALID_PROMPT", "Enter a prompt of 1–16,000 characters.")
    return text


def read_prompt(default=False):
    filename = "default_prompt.txt" if default else "system_prompt.txt"
    return validate_prompt((ROOT / "prompts" / filename).read_text(encoding="utf-8"))


def save_prompt(text):
    atomic_write(ROOT / "prompts/system_prompt.txt", validate_prompt(text))
    return text
