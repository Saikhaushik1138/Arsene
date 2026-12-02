from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, model_validator

Label = Literal["SAFE", "SUSPICIOUS", "SPAM", "PHISHING", "SCAM"]


def normalize_mode(value):
    # Previously saved preferences and requests addressed the two stages separately.
    return "hybrid" if value in ("rule_based", "llm") else value


Mode = Annotated[Literal["hybrid"], BeforeValidator(normalize_mode)]
Short = Annotated[str, StringConstraints(max_length=4096)]
Note = Annotated[str, StringConstraints(min_length=1, max_length=4096)]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Attachment(Schema):
    filename: Short | None = None
    extension: Short | None = None
    mime_type: Short | None = None
    size: int | None = Field(default=None, ge=0)


class Email(Schema):
    sender: Short = ""
    reply_to: Short = ""
    recipient: Short = ""
    subject: Short = ""
    body: str = Field(default="", max_length=200000)
    headers: dict[Short, str] = Field(default_factory=dict, max_length=256)
    urls: list[Short] = Field(default_factory=list, max_length=256)
    attachments: list[Attachment] = Field(default_factory=list, max_length=128)
    # Visible anchor text and actual destination, captured before HTML is discarded.
    links: list[Annotated[tuple[Short, Short], Field(strict=False)]] = Field(
        default_factory=list, max_length=256
    )

    @model_validator(mode="after")
    def check_headers(self):
        if sum(map(len, self.headers.values())) > 65536:
            raise ValueError("Header size exceeds limit")
        return self


class Analysis(Schema):
    mode: Mode = "hybrid"
    email: Email


class Indicator(Schema):
    category: Note
    description: Note


class Prediction(Schema):
    classification: Label
    risk_score: int = Field(ge=0, le=100)
    explanation: Note
    indicators: list[Indicator] = Field(max_length=128)
    suspicious_urls: list[Short] = Field(max_length=256)
    sender_anomalies: list[Short] = Field(max_length=128)
    header_anomalies: list[Short] = Field(max_length=128)
    attachment_warnings: list[Short] = Field(max_length=128)


class Result(Prediction):
    mode: Mode
    model: str | None
    analysis_time_ms: float
    matched_rule_count: int = Field(ge=0)
    initialization_ms: float | None = None
    end_to_end_ms: float
    warnings: list[str]
