"""Command line interface for the Model Cost Calculator."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .calculator import rank_models, recommend, recommendation_reasons
from .pricing import load_models
from .models import Workload


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="model-cost",
        description="Compare LLM models by price, speed, and context for a given workload. "
        "Uses bundled sample pricing data; verify current prices before buying.",
    )
    parser.add_argument("--input-tokens", type=int, default=None, help="Input tokens per request")
    parser.add_argument("--output-tokens", type=int, default=None, help="Output tokens per request")
    parser.add_argument("--requests-per-day", type=float, default=None, help="Requests per day")
    parser.add_argument("--requests-per-month", type=float, default=None, help="Requests per month (overrides per-day math when both are given in a file)")
    parser.add_argument("--min-context", type=int, default=None, help="Minimum context window in tokens that a model must cover")
    parser.add_argument("--max-latency-ms", type=int, default=None, help="Maximum acceptable typical latency in milliseconds")
    parser.add_argument("--days-per-month", type=int, default=30, help="Days per month used to convert daily requests (default: 30)")
    parser.add_argument("--input-file", type=str, default=None, help="Path to a JSON workload file")
    parser.add_argument("--data-file", type=str, default=None, help="Path to a custom pricing JSON file (default: bundled sample data)")
    parser.add_argument("--format", choices=["table", "json"], default="table", help="Output format (default: table)")
    parser.add_argument("--output", type=str, default=None, help="Write output to this file instead of stdout")
    parser.add_argument("--include-non-fitting", action="store_true", help="Also list models that fail the context or latency checks, sorted last")
    parser.add_argument("--list-models", action="store_true", help="List the models in the pricing data and exit")
    return parser


def _workload_from_args(args: argparse.Namespace) -> Workload:
    data: dict = {}
    if args.input_file:
        data = json.loads(Path(args.input_file).read_text(encoding="utf-8"))
    # CLI flags override file values when explicitly provided.
    if args.input_tokens is not None:
        data["input_tokens_per_request"] = args.input_tokens
    if args.output_tokens is not None:
        data["output_tokens_per_request"] = args.output_tokens
    if args.requests_per_day is not None:
        data["requests_per_day"] = args.requests_per_day
    if args.requests_per_month is not None:
        data["requests_per_month"] = args.requests_per_month
        data.pop("requests_per_day", None) if args.requests_per_day is None else None
    if args.min_context is not None:
        data["min_context_tokens"] = args.min_context
    if args.max_latency_ms is not None:
        data["max_latency_ms"] = args.max_latency_ms
    if "days_per_month" not in data:
        data["days_per_month"] = args.days_per_month
    data.setdefault("input_tokens_per_request", 0)
    data.setdefault("output_tokens_per_request", 0)
    return Workload.from_dict(data)


def _render_table(workload: Workload, results, meta: dict, rec, rec_reasons) -> str:
    lines: list[str] = []
    lines.append("Model Cost Calculator")
    lines.append(f"Pricing data: bundled sample data, last updated {meta.get('last_updated')} (verify current prices before buying)")
    lines.append(
        f"Workload: {workload.input_tokens_per_request:,} input + {workload.output_tokens_per_request:,} output tokens "
        f"per request, {workload.monthly_requests:,.0f} requests per month, "
        f"required context {workload.required_context_tokens:,} tokens"
    )
    lines.append("")
    header = f"{'#':<3} {'Model':<26} {'Provider':<16} {'Context':>10} {'Latency':>9} {'$/request':>11} {'$/month':>10} {'Fits':>5}"
    lines.append(header)
    lines.append("-" * len(header))
    for i, r in enumerate(results, start=1):
        latency = f"{r.model.typical_latency_ms} ms" if r.model.typical_latency_ms is not None else "n/a"
        lines.append(
            f"{i:<3} {r.model.name:<26} {r.model.provider:<16} {r.model.context_window_tokens:>10,} {latency:>9} "
            f"{r.cost_per_request:>11.6f} {r.monthly_cost:>10.2f} {'yes' if r.fits else 'no':>5}"
        )
    lines.append("")
    if rec is None:
        lines.append("Recommendation: no model fits this workload. Lower the context or latency requirement, or add a larger model to the pricing data.")
    else:
        lines.append(f"Recommendation: {rec.model.name} ({rec.model.provider})")
        for reason in rec_reasons:
            lines.append(f"  - {reason}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        models, meta = load_models(args.data_file)
    except (OSError, ValueError, KeyError) as exc:
        print(f"Error loading pricing data: {exc}", file=sys.stderr)
        return 2

    if args.list_models:
        out = "\n".join(f"{m.id}\t{m.name}\t{m.provider}\tcontext={m.context_window_tokens}" for m in models)
        print(out)
        return 0

    try:
        workload = _workload_from_args(args)
    except (OSError, ValueError, KeyError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    results = rank_models(models, workload, include_non_fitting=args.include_non_fitting)
    rec = recommend(results)
    rec_reasons = recommendation_reasons(rec, results) if rec else []

    if args.format == "json":
        payload = {
            "pricing_data": meta,
            "workload": workload.to_dict(),
            "results": [r.to_dict() for r in results],
            "recommendation": (
                {"model_id": rec.model.id, "model_name": rec.model.name, "reasons": rec_reasons} if rec else None
            ),
        }
        text = json.dumps(payload, indent=2)
    else:
        text = _render_table(workload, results, meta, rec, rec_reasons)

    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
