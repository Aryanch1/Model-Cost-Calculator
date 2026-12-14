"""Model Cost Calculator: compare LLM models by price, speed, and context."""

from .calculator import calculate_cost, find_model, rank_models, recommend, recommendation_reasons
from .pricing import load_models
from .models import CostResult, ModelInfo, Workload

__version__ = "1.0.0"
__all__ = [
    "CostResult",
    "ModelInfo",
    "Workload",
    "calculate_cost",
    "find_model",
    "load_models",
    "rank_models",
    "recommend",
    "recommendation_reasons",
    "__version__",
]
