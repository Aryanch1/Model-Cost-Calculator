"""Core data types for the Model Cost Calculator."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ModelInfo:
    id: str
    name: str
    provider: str
    input_price_per_1m: float
    output_price_per_1m: float
    context_window_tokens: int
    typical_latency_ms: int | None = None
    output_tokens_per_second: float | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "ModelInfo":
        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            provider=str(data["provider"]),
            input_price_per_1m=float(data["input_price_per_1m"]),
            output_price_per_1m=float(data["output_price_per_1m"]),
            context_window_tokens=int(data["context_window_tokens"]),
            typical_latency_ms=(int(data["typical_latency_ms"]) if data.get("typical_latency_ms") is not None else None),
            output_tokens_per_second=(float(data["output_tokens_per_second"]) if data.get("output_tokens_per_second") is not None else None),
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "provider": self.provider,
            "input_price_per_1m": self.input_price_per_1m,
            "output_price_per_1m": self.output_price_per_1m,
            "context_window_tokens": self.context_window_tokens,
            "typical_latency_ms": self.typical_latency_ms,
            "output_tokens_per_second": self.output_tokens_per_second,
        }


@dataclass(frozen=True)
class Workload:
    input_tokens_per_request: int
    output_tokens_per_request: int
    requests_per_day: float | None = None
    requests_per_month: float | None = None
    min_context_tokens: int | None = None
    max_latency_ms: int | None = None
    days_per_month: int = 30

    def __post_init__(self) -> None:
        if self.input_tokens_per_request < 0 or self.output_tokens_per_request < 0:
            raise ValueError("Token counts cannot be negative")
        if self.requests_per_day is None and self.requests_per_month is None:
            raise ValueError("Provide requests_per_day or requests_per_month")
        if self.requests_per_day is not None and self.requests_per_day < 0:
            raise ValueError("requests_per_day cannot be negative")
        if self.requests_per_month is not None and self.requests_per_month < 0:
            raise ValueError("requests_per_month cannot be negative")
        if self.days_per_month <= 0:
            raise ValueError("days_per_month must be positive")

    @property
    def monthly_requests(self) -> float:
        if self.requests_per_month is not None:
            return float(self.requests_per_month)
        return float(self.requests_per_day) * self.days_per_month  # type: ignore[operator]

    @property
    def tokens_per_request(self) -> int:
        return self.input_tokens_per_request + self.output_tokens_per_request

    @property
    def required_context_tokens(self) -> int:
        needed = self.tokens_per_request
        if self.min_context_tokens is not None:
            needed = max(needed, self.min_context_tokens)
        return needed

    @classmethod
    def from_dict(cls, data: dict) -> "Workload":
        return cls(
            input_tokens_per_request=int(data.get("input_tokens_per_request", 0)),
            output_tokens_per_request=int(data.get("output_tokens_per_request", 0)),
            requests_per_day=data.get("requests_per_day"),
            requests_per_month=data.get("requests_per_month"),
            min_context_tokens=data.get("min_context_tokens"),
            max_latency_ms=data.get("max_latency_ms"),
            days_per_month=int(data.get("days_per_month", 30)),
        )

    def to_dict(self) -> dict:
        return {
            "input_tokens_per_request": self.input_tokens_per_request,
            "output_tokens_per_request": self.output_tokens_per_request,
            "requests_per_day": self.requests_per_day,
            "requests_per_month": self.requests_per_month,
            "requests_per_month_resolved": self.monthly_requests,
            "min_context_tokens": self.min_context_tokens,
            "max_latency_ms": self.max_latency_ms,
            "days_per_month": self.days_per_month,
        }


@dataclass(frozen=True)
class CostResult:
    model: ModelInfo
    fits_context: bool
    fits_latency: bool
    cost_per_request: float
    monthly_cost: float
    monthly_input_tokens: float
    monthly_output_tokens: float
    reasons: list[str] = field(default_factory=list)

    @property
    def fits(self) -> bool:
        return self.fits_context and self.fits_latency

    def to_dict(self) -> dict:
        return {
            "model_id": self.model.id,
            "model_name": self.model.name,
            "provider": self.model.provider,
            "context_window_tokens": self.model.context_window_tokens,
            "typical_latency_ms": self.model.typical_latency_ms,
            "output_tokens_per_second": self.model.output_tokens_per_second,
            "fits_context": self.fits_context,
            "fits_latency": self.fits_latency,
            "fits": self.fits,
            "cost_per_request_usd": round(self.cost_per_request, 6),
            "monthly_cost_usd": round(self.monthly_cost, 2),
            "monthly_input_tokens": self.monthly_input_tokens,
            "monthly_output_tokens": self.monthly_output_tokens,
            "reasons": list(self.reasons),
        }
