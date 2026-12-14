import pytest

from model_cost_calculator import (
    ModelInfo,
    Workload,
    calculate_cost,
    find_model,
    load_models,
    rank_models,
    recommend,
)


def make_model(**overrides):
    base = dict(
        id="test-model",
        name="Test Model",
        provider="TestCo",
        input_price_per_1m=1.0,
        output_price_per_1m=2.0,
        context_window_tokens=100_000,
        typical_latency_ms=800,
        output_tokens_per_second=50,
    )
    base.update(overrides)
    return ModelInfo(**base)


def test_cost_math_known_values():
    model = make_model()
    workload = Workload(input_tokens_per_request=1000, output_tokens_per_request=500, requests_per_month=10_000)
    result = calculate_cost(model, workload)
    # Per request: (1000*1 + 500*2)/1e6 = 0.002 ; monthly = 0.002*10000 = 20
    assert result.cost_per_request == pytest.approx(0.002)
    assert result.monthly_cost == pytest.approx(20.0)
    assert result.monthly_input_tokens == 10_000_000
    assert result.monthly_output_tokens == 5_000_000


def test_requests_per_day_converts_to_month():
    workload = Workload(input_tokens_per_request=100, output_tokens_per_request=100, requests_per_day=100)
    assert workload.monthly_requests == 3000


def test_requests_per_month_takes_precedence():
    workload = Workload(
        input_tokens_per_request=100, output_tokens_per_request=100,
        requests_per_day=100, requests_per_month=999,
    )
    assert workload.monthly_requests == 999


def test_zero_tokens_costs_zero():
    model = make_model()
    workload = Workload(input_tokens_per_request=0, output_tokens_per_request=0, requests_per_day=1000)
    result = calculate_cost(model, workload)
    assert result.cost_per_request == 0
    assert result.monthly_cost == 0
    assert result.fits_context is True


def test_zero_requests_costs_zero():
    model = make_model()
    workload = Workload(input_tokens_per_request=5000, output_tokens_per_request=5000, requests_per_day=0)
    assert calculate_cost(model, workload).monthly_cost == 0


def test_context_filtering_excludes_small_window():
    small = make_model(id="small", context_window_tokens=1000)
    big = make_model(id="big", context_window_tokens=200_000)
    workload = Workload(input_tokens_per_request=4000, output_tokens_per_request=1000, requests_per_day=10)
    ranked = rank_models([small, big], workload)
    assert [r.model.id for r in ranked] == ["big"]


def test_min_context_requirement_is_enforced():
    model = make_model(context_window_tokens=50_000)
    workload = Workload(
        input_tokens_per_request=100, output_tokens_per_request=100,
        requests_per_day=10, min_context_tokens=100_000,
    )
    assert calculate_cost(model, workload).fits_context is False
    assert rank_models([model], workload) == []


def test_include_non_fitting_sorts_them_last():
    small = make_model(id="small", context_window_tokens=10, input_price_per_1m=0.01, output_price_per_1m=0.01)
    big = make_model(id="big", context_window_tokens=200_000)
    workload = Workload(input_tokens_per_request=4000, output_tokens_per_request=1000, requests_per_day=10)
    ranked = rank_models([small, big], workload, include_non_fitting=True)
    assert [r.model.id for r in ranked] == ["big", "small"]
    assert ranked[-1].fits is False


def test_ranking_is_cheapest_first():
    cheap = make_model(id="cheap", input_price_per_1m=0.1, output_price_per_1m=0.1)
    pricey = make_model(id="pricey", input_price_per_1m=5.0, output_price_per_1m=5.0)
    workload = Workload(input_tokens_per_request=1000, output_tokens_per_request=1000, requests_per_day=100)
    ranked = rank_models([pricey, cheap], workload)
    assert [r.model.id for r in ranked] == ["cheap", "pricey"]
    assert ranked[0].monthly_cost < ranked[1].monthly_cost


def test_latency_filtering():
    slow = make_model(id="slow", typical_latency_ms=5000)
    fast = make_model(id="fast", typical_latency_ms=300)
    workload = Workload(
        input_tokens_per_request=100, output_tokens_per_request=100,
        requests_per_day=10, max_latency_ms=1000,
    )
    ranked = rank_models([slow, fast], workload)
    assert [r.model.id for r in ranked] == ["fast"]


def test_recommend_returns_none_when_nothing_fits():
    model = make_model(context_window_tokens=10)
    workload = Workload(input_tokens_per_request=9000, output_tokens_per_request=9000, requests_per_day=1)
    assert recommend(rank_models([model], workload, include_non_fitting=True)) is None


def test_recommend_picks_cheapest_fitting():
    cheap = make_model(id="cheap", input_price_per_1m=0.1, output_price_per_1m=0.1)
    pricey = make_model(id="pricey", input_price_per_1m=5.0, output_price_per_1m=5.0)
    workload = Workload(input_tokens_per_request=1000, output_tokens_per_request=1000, requests_per_day=10)
    rec = recommend(rank_models([pricey, cheap], workload))
    assert rec is not None and rec.model.id == "cheap"


def test_unknown_model_raises_with_known_list():
    models, _ = load_models()
    with pytest.raises(ValueError, match="Unknown model"):
        find_model(models, "no-such-model-xyz")


def test_find_model_by_id():
    models, _ = load_models()
    found = find_model(models, "gpt-4o-mini")
    assert found.name == "GPT-4o mini"


def test_negative_tokens_rejected():
    with pytest.raises(ValueError):
        Workload(input_tokens_per_request=-1, output_tokens_per_request=0, requests_per_day=1)


def test_missing_request_volume_rejected():
    with pytest.raises(ValueError):
        Workload(input_tokens_per_request=10, output_tokens_per_request=10)


def test_bundled_data_is_labelled_and_dated():
    models, meta = load_models()
    assert len(models) >= 8
    assert meta["last_updated"] == "2026-12-10"
    assert "sample" in meta["data_note"].lower()
    assert all(m.context_window_tokens > 0 for m in models)
    assert all(m.input_price_per_1m >= 0 for m in models)
