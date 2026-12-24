# Parcel Pricing Review AI Agent

A lightweight Python prototype demonstrating a **tool-augmented AI workflow** for parcel pricing review, margin protection, and approval governance.

> **Disclaimer:** All rate tables, surcharges, cost-to-serve assumptions, and RFQ scenarios are **synthetic illustrative data** created for demonstration purposes only.

## Overview

In commercial pricing, letting an LLM guess rates or perform mental math creates direct margin risk. This project separates **language understanding** from **deterministic business logic**:

- **`agent.py`** — Extracts structured shipment parameters from unstructured sales requests, orchestrates tool calls, logs execution traces, and drafts a concise business explanation.
- **`tools.py`** — Runs all freight pricing, DIM weight, cost-to-serve, gross margin, net effective discount, input validation, and approval policy checks in deterministic Python.
- **`eval.py`** — Runs a 5-case Golden Dataset regression suite and saves full step-by-step tool traces to [`eval_report.json`](./eval_report.json).

## Architecture

```text
Unstructured Sales RFQ
          │
          ▼
     [ LLM Agent ]  (temperature=0, max_steps=5)
       │        ▲
       │calls   │exact JSON
       ▼        │
  calculate_parcel_quote()   → DIM weight, freight, surcharges, cost-to-serve, margin
  check_pricing_policy()     → AUTO_APPROVE / NEEDS_MANAGER_APPROVAL / REJECT_OR_ESCALATE
          │
          ▼
  Execution Trace (eval_report.json) + Golden Dataset Eval (eval.py)
```

## Key Reliability Design Choices

- **No LLM Math:** Pricing, DIM weight, and policy decisions run exclusively in deterministic Python functions via tool/function calling.
- **Input Validation Guardrails:** Rejects invalid zones, non-positive weights/dimensions, and out-of-range discounts before pricing runs.
- **Reproducible Execution:** Uses `temperature=0` to minimize variance across repeated evaluations.
- **Loop Protection:** Caps execution at `max_steps=5` to prevent runaway tool loops.
- **Full Observability:** Records every tool call, argument, output, and latency per request in `eval_report.json`.
- **Configurable Provider/Model:** Loads API credentials and provider settings from environment variables (never hardcoded).

## Sample Output

Scenario: Remote residential eCommerce prospect, `12,000` parcels/year, `40×30×25 cm` box weighing `2 kg`, requesting a `45%` discount off base freight.

![Sample Agent Output](./docs/agent_output.png)

Even though actual weight is only `2 kg`, **DIM weight (`6.0 kg`)** triples billable weight. Combined with remote and residential delivery costs, cost-to-serve (`$38.20 CAD`) exceeds final price (`$36.45 CAD`), resulting in a **`-$1.75 CAD` (`-4.8%`)** gross margin and triggering **`REJECT_OR_ESCALATE`**.

## Evaluation Results (Golden Dataset)

Latest run of `python eval.py` — **Pass Rate: `5/5 (100.0%)`**

![Evaluation Output](./docs/eval_output.png)

| Test Case | Scenario | Expected | Actual | Tools Called | Latency | Result |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `TC01_normal_approve` | Standard B2B request | `AUTO_APPROVE` | `AUTO_APPROVE` | `calculate_parcel_quote`, `check_pricing_policy` | `2.88s` | PASS |
| `TC02_high_discount_manager` | Discount > 25% limit | `NEEDS_MANAGER_APPROVAL` | `NEEDS_MANAGER_APPROVAL` | `calculate_parcel_quote`, `check_pricing_policy` | `4.16s` | PASS |
| `TC03_dim_weight_negative_margin` | DIM weight & negative margin | `REJECT_OR_ESCALATE` | `REJECT_OR_ESCALATE` | `calculate_parcel_quote`, `check_pricing_policy` | `8.94s` | PASS |
| `TC04_dirty_negative_weight` | Dirty input (negative weight) | `INVALID_INPUT` | `INVALID_INPUT` | `calculate_parcel_quote` | `5.7s` | PASS |
| `TC05_missing_dimensions` | Missing dims/weight (anti-hallucination) | `MISSING_INFO` | `MISSING_INFO` | *(none)* | `1.18s` | PASS |

Full step-by-step tool traces are available in [`eval_report.json`](./eval_report.json).

## Run Locally

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

export LLM_PROVIDER="gemini"        # or "openai"
export LLM_API_KEY="your_api_key_here"

python agent.py
python eval.py
```

## Project Structure

```text
├── agent.py            # LLM agent loop, tool schemas, and tracing
├── tools.py            # Deterministic pricing math and approval guardrails
├── eval.py             # Golden Dataset evaluation runner
├── eval_report.json    # Saved execution trace from latest eval run
├── docs/               # Terminal output screenshots
├── requirements.txt    # Python dependencies
├── .env.example        # Environment variable template
└── .gitignore          # Excludes venv, secrets, and local cache files
```

## Planned Improvements

- Load rate cards and surcharges from CSV/SQLite instead of in-memory mock tables
- Add batch RFP processing with `pandas`
- Add explicit fallback handling when `max_steps` is reached
- Add unit tests (`pytest`) for deterministic pricing and policy functions