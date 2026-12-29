# Parcel Pricing Review AI Agent

A small Python prototype where an AI agent reads a sales request, lets plain Python code do the pricing math, and tells you whether the quote can be approved.

> All rates, surcharges, costs and RFQ scenarios here are made-up data for demo purposes.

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

## Sample Output

Here's a tricky one: a new eCommerce prospect ships `12,000` parcels a year to remote residential addresses. Each box is `40×30×25 cm`, weighs `2 kg`, and they're asking for `45%` off base freight.

![Sample Agent Output](./docs/agent_output.png)

The box only weighs `2 kg`, but its size gives it a DIM weight of `6.0 kg`, so we bill three times the actual weight. Even then, remote and residential delivery push our cost (`$38.20 CAD`) above the final price (`$36.45 CAD`). We'd lose `$1.75 CAD` per parcel (`-4.8%` margin), so the agent returns `REJECT_OR_ESCALATE`.

## Evaluation Results

We test the agent against five sample cases (our Golden Dataset). In the latest run of `python eval.py`, all `5/5` passed.

![Evaluation Output](./docs/eval_output.png)

| Test Case | Scenario | Expected | Actual | Tools Called | Latency | Result |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `TC01_normal_approve` | Standard B2B request | `AUTO_APPROVE` | `AUTO_APPROVE` | `calculate_parcel_quote`, `check_pricing_policy` | `2.88s` | PASS |
| `TC02_high_discount_manager` | Discount > 25% limit | `NEEDS_MANAGER_APPROVAL` | `NEEDS_MANAGER_APPROVAL` | `calculate_parcel_quote`, `check_pricing_policy` | `4.16s` | PASS |
| `TC03_dim_weight_negative_margin` | DIM weight & negative margin | `REJECT_OR_ESCALATE` | `REJECT_OR_ESCALATE` | `calculate_parcel_quote`, `check_pricing_policy` | `8.94s` | PASS |
| `TC04_dirty_negative_weight` | Dirty input (negative weight) | `INVALID_INPUT` | `INVALID_INPUT` | `calculate_parcel_quote` | `5.7s` | PASS |
| `TC05_missing_dimensions` | Missing dims/weight (anti-hallucination) | `MISSING_INFO` | `MISSING_INFO` | *(none)* | `1.18s` | PASS |

If you want to see every step the agent took, check [`eval_report.json`](./eval_report.json).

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
