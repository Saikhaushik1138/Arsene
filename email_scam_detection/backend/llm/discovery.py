"""Inspect GGUF v2/v3 metadata without mapping tensor weights."""

import struct
from backend.config import ROOT

BUNDLED_MODEL = ROOT.parent / "Arsene.app" / "Contents" / "Resources" / "Qwen.gguf"

FORMATS = {0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i", 6: "f", 7: "?", 10: "Q", 11: "q", 12: "d"}
QUANTS = {
    0: "F32",
    1: "F16",
    2: "Q4_0",
    3: "Q4_1",
    7: "Q8_0",
    10: "Q2_K",
    11: "Q3_K_S",
    12: "Q3_K_M",
    13: "Q3_K_L",
    14: "Q4_K_S",
    15: "Q4_K_M",
    16: "Q5_K_S",
    17: "Q5_K_M",
    18: "Q6_K",
}


def metadata(path):
    # The tokenizer vocabulary can be large. Only retain the identity fields used by discovery.
    wanted = {
        "general.name",
        "general.basename",
        "general.finetune",
        "general.architecture",
        "general.size_label",
        "general.file_type",
        "qwen3.context_length",
    }
    boundary = min(path.stat().st_size, 64 * 1024**2)
    with path.open("rb") as f:

        def number(fmt):
            return struct.unpack("<" + fmt, f.read(struct.calcsize("<" + fmt)))[0]

        def string(keep=True):
            size = number("Q")
            if f.tell() + size > boundary or (keep and size > 4096):
                raise ValueError
            if keep:
                return f.read(size).decode("utf-8")
            f.seek(size, 1)

        if f.read(4) != b"GGUF" or number("I") not in (2, 3) or not number("Q"):
            raise ValueError
        count = number("Q")
        if count > 16384:
            raise ValueError
        values = {}
        for _ in range(count):
            key = string()
            kind = number("I")
            if kind == 8:
                keep = key in wanted
                value = string(keep)
            elif kind == 9:
                item, length = number("I"), number("Q")
                if length > 2_000_000:
                    raise ValueError
                if item == 8:
                    for _ in range(length):
                        string(False)
                else:
                    f.seek(struct.calcsize("<" + FORMATS[item]) * length, 1)
                continue
            else:
                value = number(FORMATS[kind])
            if f.tell() > boundary:
                raise ValueError
            if value is not None and key in wanted:
                values[key] = value
        if f.tell() >= path.stat().st_size:
            raise ValueError
        return values


def inspect(path):
    info = dict(
        path=str(path),
        filename=path.name,
        size=path.stat().st_size,
        name=path.stem,
        architecture=None,
        quantization=None,
        context_length=None,
        compatible=False,
        status="Unsupported format",
    )
    if path.suffix.lower() != ".gguf":
        return info
    try:
        m = metadata(path)
        name = m.get("general.name", path.stem)
        arch = m.get("general.architecture")
        identity = " ".join(
            str(m.get(k, ""))
            for k in ("general.name", "general.basename", "general.finetune", "general.size_label")
        ).lower()
        supported = arch == "qwen3" and "instruct" in identity
        if not isinstance(name, str) or (arch is not None and not isinstance(arch, str)):
            raise ValueError
        context = m.get(f"{arch}.context_length")
        if context is not None and type(context) is not int:
            raise ValueError
        ft = m.get("general.file_type")
        info.update(
            name=name,
            architecture=arch,
            quantization=QUANTS.get(ft, str(ft) if ft is not None else None),
            context_length=context,
            compatible=supported,
            status="Candidate for loading" if supported else "Outside selected model scope",
        )
    except (OSError, ValueError, KeyError, struct.error):
        info["status"] = "Invalid GGUF metadata"
    return info


def discover(directories):
    found = {}
    for entry in directories:
        directory = (ROOT / entry).expanduser().resolve()
        try:
            entries = list(directory.iterdir())
        except OSError:
            entries = []
        if directory == ROOT / "models":
            entries.append(BUNDLED_MODEL)
        for path in entries:
            if path.is_symlink() or path.suffix.lower() not in {".gguf", ".onnx", ".safetensors", ".bin"}:
                continue
            try:
                if path.is_file():
                    found[str(path)] = inspect(path)
            except OSError:
                continue
    return found
