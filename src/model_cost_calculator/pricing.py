"""Loading bundled and custom pricing data."""
from __future__ import annotations

import json
from importlib import resources
from pathlib import Path

from .models import ModelInfo

DEFAULT_DATA_PACKAGE = "model_cost_calculator.data"
DEFAULT_DATA_FILE = "models.json"


def _parse(payload: dict) -> tuple[list[ModelInfo], dict]:
    models = [ModelInfo.from_dict(item) for item in payload.get("models", [])]
    meta = {
        "last_updated": payload.get("last_updated"),
        "data_note": payload.get("data_note"),
        "currency": payload.get("currency", "USD"),
        "price_unit": payload.get("price_unit"),
    }
    return models, meta


def load_bundled() -> tuple[list[ModelInfo], dict]:
    text = resources.files(DEFAULT_DATA_PACKAGE).joinpath(DEFAULT_DATA_FILE).read_text(encoding="utf-8")
    return _parse(json.loads(text))


def load_from_path(path: str | Path) -> tuple[list[ModelInfo], dict]:
    return _parse(json.loads(Path(path).read_text(encoding="utf-8")))


def load_models(path: str | Path | None = None) -> tuple[list[ModelInfo], dict]:
    if path is None:
        return load_bundled()
    return load_from_path(path)
