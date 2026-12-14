import json

from model_cost_calculator.cli import main


def test_cli_help(capsys):
    try:
        main(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    out = capsys.readouterr().out
    assert "Compare LLM models" in out
    assert "--input-tokens" in out


def test_cli_table_run(capsys):
    code = main(["--input-tokens", "2000", "--output-tokens", "500", "--requests-per-day", "1000"])
    assert code == 0
    out = capsys.readouterr().out
    assert "Recommendation:" in out
    assert "bundled sample data" in out
    assert "Llama 3.1 8B Instruct" in out


def test_cli_json_output(capsys):
    code = main([
        "--input-tokens", "2000", "--output-tokens", "500",
        "--requests-per-month", "30000", "--format", "json",
    ])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["recommendation"]["model_id"] == "llama-3.1-8b-instruct"
    assert payload["results"][0]["monthly_cost_usd"] == 4.2
    assert payload["pricing_data"]["last_updated"] == "2026-12-10"


def test_cli_list_models(capsys):
    assert main(["--list-models"]) == 0
    out = capsys.readouterr().out
    assert "gpt-4o-mini" in out


def test_cli_input_file(tmp_path, capsys):
    workload_file = tmp_path / "workload.json"
    workload_file.write_text(json.dumps({
        "input_tokens_per_request": 100,
        "output_tokens_per_request": 100,
        "requests_per_day": 10,
        "min_context_tokens": 500000,
    }), encoding="utf-8")
    assert main(["--input-file", str(workload_file)]) == 0
    out = capsys.readouterr().out
    # Only the 1M context models fit a 500k minimum.
    assert "Gemini 2.5 Flash Lite" in out
    assert "GPT-4o mini" not in out


def test_cli_output_file(tmp_path):
    target = tmp_path / "result.json"
    code = main([
        "--input-tokens", "10", "--output-tokens", "10",
        "--requests-per-day", "1", "--format", "json", "--output", str(target),
    ])
    assert code == 0
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert "results" in payload


def test_cli_missing_volume_is_an_error(capsys):
    code = main(["--input-tokens", "100", "--output-tokens", "100"])
    assert code == 2
    assert "Error" in capsys.readouterr().err
