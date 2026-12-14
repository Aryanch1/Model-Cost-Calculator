# Model Cost Calculator

Author: Aryanmouli Cherupalli

Compare large language models by price, speed, and context window for your
actual workload, before you commit to a provider. You describe the workload
once (tokens per request and request volume), and the tool works out the
monthly cost for every model in its pricing data, drops the models that
cannot fit your context or latency needs, ranks the rest cheapest first,
and recommends one with the reasons spelled out.

No API keys, no network calls, no live price scraping. The math is plain,
auditable arithmetic you can check by hand.

## Important: the pricing data is bundled sample data

The prices, latencies, and speeds in
`src/model_cost_calculator/data/models.json` are **bundled sample data,
last updated 2026-12-10**, included so the tool runs offline and the tests
are reproducible. Provider prices change often. **Verify current prices on
each provider pricing page before making a buying decision.** To use your
own numbers, copy the JSON file, edit it, and pass it with `--data-file`.

## Features

- Monthly and per request cost for a workload, from input and output token counts
- Request volume as requests per day or requests per month
- Context fit check: a model must cover input plus output tokens, and any
  minimum context you set
- Optional latency ceiling based on each model's typical latency
- Ranked table, cheapest fitting model first, plus a recommendation with reasons
- JSON input (a workload file) and JSON output for scripting
- Custom pricing data via `--data-file`, and `--list-models` to inspect the data
- Usable as a Python library as well as a CLI

## How to run

Requires Python 3.10 or newer.

```bash
pip install -e .
model-cost --help
```

Or without installing, from the repo root:

```bash
PYTHONPATH=src python -m model_cost_calculator.cli --help
```

### Examples

```bash
# Flags
model-cost --input-tokens 2000 --output-tokens 500 --requests-per-day 1000

# A workload file (see examples/workload.json)
model-cost --input-file examples/workload.json

# Only models that fit a 500k context and answer within 1 second, as JSON
model-cost --input-tokens 8000 --output-tokens 1000 --requests-per-month 50000 \
  --min-context 500000 --max-latency-ms 1000 --format json

# Write the result to a file
model-cost --input-file examples/workload.json --format json --output result.json
```

### Library use

```python
from model_cost_calculator import Workload, load_models, rank_models, recommend

models, meta = load_models()
workload = Workload(
    input_tokens_per_request=2000,
    output_tokens_per_request=500,
    requests_per_day=1000,
)
ranked = rank_models(models, workload)
best = recommend(ranked)
print(best.model.name, best.monthly_cost)
```

## Demo

Real output from running the tool in this repo on 2026-12-14:

```bash
$ model-cost --input-file examples/workload.json
```

```text
Model Cost Calculator
Pricing data: bundled sample data, last updated 2026-12-10 (verify current prices before buying)
Workload: 2,000 input + 500 output tokens per request, 30,000 requests per month, required context 2,500 tokens

#   Model                      Provider            Context   Latency   $/request    $/month  Fits
-------------------------------------------------------------------------------------------------
1   Llama 3.1 8B Instruct      Meta (hosted)       128,000    500 ms    0.000140       4.20   yes
2   Gemini 2.5 Flash Lite      Google            1,000,000    600 ms    0.000400      12.00   yes
3   GPT-4o mini                OpenAI              128,000    800 ms    0.000600      18.00   yes
4   DeepSeek Chat              DeepSeek            128,000   1200 ms    0.001090      32.70   yes
5   GPT-5 mini                 OpenAI              400,000   1000 ms    0.001500      45.00   yes
6   Gemini 2.5 Flash           Google            1,000,000    900 ms    0.001850      55.50   yes
7   Claude Haiku 4.5           Anthropic           200,000    900 ms    0.004500     135.00   yes
8   GPT-5                      OpenAI              400,000   1500 ms    0.007500     225.00   yes
9   GPT-4o                     OpenAI              128,000   1100 ms    0.010000     300.00   yes
10  Claude Sonnet 4.5          Anthropic           200,000   1400 ms    0.013500     405.00   yes

Recommendation: Llama 3.1 8B Instruct (Meta (hosted))
  - Lowest monthly cost among fitting models at $4.20 per month
  - Costs $0.000140 per request
  - context window 128,000 covers required 2,500
  - Saves $400.80 per month versus the priciest fitting model (Claude Sonnet 4.5)
  - Generates about 120 output tokens per second (bundled sample figure)
```

For this workload (2,000 input and 500 output tokens per request, 1,000
requests a day), the cheapest fitting model in the bundled sample data is
Llama 3.1 8B Instruct at $4.20 per month, and the priciest fitting model
costs about 96 times more. That spread is exactly why a quick estimate
before choosing a model is worth doing.

## How the cost math works

```text
cost per request = (input tokens x input price + output tokens x output price) / 1,000,000
monthly cost     = cost per request x requests per month
requests per month = requests per day x 30   (change with --days-per-month)
```

A model fits when its context window covers the required context
(the larger of input plus output tokens and `--min-context`) and, when a
latency ceiling is set, its typical latency is within it. Ranking is by
monthly cost, cheapest first. The recommendation is the cheapest fitting
model; quality differences between models are real and are not part of
this math, so treat the recommendation as the cost starting point, not
the whole decision.

## Architecture

```text
src/model_cost_calculator/
  models.py      ModelInfo, Workload, and CostResult dataclasses, with validation
  pricing.py     Loads the bundled pricing JSON (or a custom file) into ModelInfo objects
  calculator.py  Cost math, context and latency checks, ranking, recommendation
  cli.py         Argument parsing, table and JSON rendering, exit codes
  data/
    models.json  Bundled sample pricing data (dated, labelled as sample data)
tests/
  test_calculator.py  Cost math, ranking, context and latency filtering, edge cases
  test_cli.py         CLI help, table and JSON output, input files, error handling
examples/
  workload.json  The demo workload used above
```

The library has no third party runtime dependencies. The CLI is a thin
layer over the library, so every number in the table can be reproduced
from Python in a few lines.

## Tests

```bash
pip install -e ".[dev]"
python -m pytest -q
```

Result on 2026-12-14: **24 passed**. The suite covers cost math with known
values, daily to monthly conversion, ranking order, context and latency
filtering, the recommendation logic, zero token and zero request edge
cases, unknown model errors, negative input validation, the bundled data
labelling, and the CLI in table, JSON, list, file input, and file output
modes.

## Limitations

- Bundled sample prices are a snapshot from 2026-12-10, not live prices.
- Cost only: the tool does not score answer quality, rate limits, or
  provider reliability.
- Latency and speed figures are typical sample values, not measurements
  of your workload or region.
- No caching, batch, or tiered pricing discounts are modelled.

## License

MIT License. Copyright (c) 2026 Aryanmouli Cherupalli. See [LICENSE](LICENSE).
