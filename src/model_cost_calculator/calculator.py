"""Cost math, context and latency checks, ranking, and recommendation."""
from __future__ import annotations

from .models import CostResult, ModelInfo, Workload


def calculate_cost(model: ModelInfo, workload: Workload) -> CostResult:
    monthly_requests = workload.monthly_requests
    monthly_input = workload.input_tokens_per_request * monthly_requests
    monthly_output = workload.output_tokens_per_request * monthly_requests
    cost_per_request = (
        workload.input_tokens_per_request * model.input_price_per_1m
        + workload.output_tokens_per_request * model.output_price_per_1m
    ) / 1_000_000
    monthly_cost = cost_per_request * monthly_requests

    required = workload.required_context_tokens
    fits_context = model.context_window_tokens >= required
    fits_latency = True
    if workload.max_latency_ms is not None and model.typical_latency_ms is not None:
        fits_latency = model.typical_latency_ms <= workload.max_latency_ms

    reasons: list[str] = []
    if fits_context:
        reasons.append(
            f"context window {model.context_window_tokens:,} covers required {required:,}"
        )
    else:
        reasons.append(
            f"context window {model.context_window_tokens:,} is below required {required:,}"
        )
    if workload.max_latency_ms is not None:
        if fits_latency:
            reasons.append(f"typical latency {model.typical_latency_ms} ms is within {workload.max_latency_ms} ms")
        else:
            reasons.append(f"typical latency {model.typical_latency_ms} ms exceeds {workload.max_latency_ms} ms")

    return CostResult(
        model=model,
        fits_context=fits_context,
        fits_latency=fits_latency,
        cost_per_request=cost_per_request,
        monthly_cost=monthly_cost,
        monthly_input_tokens=monthly_input,
        monthly_output_tokens=monthly_output,
        reasons=reasons,
    )


def rank_models(models: list[ModelInfo], workload: Workload, *, include_non_fitting: bool = False) -> list[CostResult]:
    """Rank fitting models cheapest first. Non-fitting models are excluded
    unless include_non_fitting is True, in which case they sort last."""
    results = [calculate_cost(m, workload) for m in models]
    fitting = sorted((r for r in results if r.fits), key=lambda r: (r.monthly_cost, r.model.id))
    if not include_non_fitting:
        return fitting
    non_fitting = sorted((r for r in results if not r.fits), key=lambda r: (r.monthly_cost, r.model.id))
    return fitting + non_fitting


def find_model(models: list[ModelInfo], model_id: str) -> ModelInfo:
    for model in models:
        if model.id == model_id:
            return model
    known = ", ".join(sorted(m.id for m in models))
    raise ValueError(f"Unknown model '{model_id}'. Known models: {known}")


def recommend(results: list[CostResult]) -> CostResult | None:
    """Return the cheapest fitting result, or None if nothing fits."""
    fitting = [r for r in results if r.fits]
    if not fitting:
        return None
    return min(fitting, key=lambda r: (r.monthly_cost, r.model.id))


def recommendation_reasons(result: CostResult, results: list[CostResult]) -> list[str]:
    reasons = [
        f"Lowest monthly cost among fitting models at ${result.monthly_cost:,.2f} per month",
        f"Costs ${result.cost_per_request:.6f} per request",
    ]
    reasons.extend(result.reasons)
    fitting = [r for r in results if r.fits]
    if len(fitting) > 1:
        priciest = max(fitting, key=lambda r: r.monthly_cost)
        if priciest.model.id != result.model.id and priciest.monthly_cost > 0:
            saving = priciest.monthly_cost - result.monthly_cost
            reasons.append(
                f"Saves ${saving:,.2f} per month versus the priciest fitting model ({priciest.model.name})"
            )
    if result.model.output_tokens_per_second is not None:
        reasons.append(f"Generates about {result.model.output_tokens_per_second:g} output tokens per second (bundled sample figure)")
    return reasons
