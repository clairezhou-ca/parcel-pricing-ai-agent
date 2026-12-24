import json
import os
import time
from openai import OpenAI
from tools import calculate_parcel_quote, check_pricing_policy

def get_client_and_model():
    provider = os.environ.get("LLM_PROVIDER", "gemini").lower()
    api_key = os.environ.get("LLM_API_KEY")
    if not api_key:
        raise ValueError("请先在终端设置环境变量 LLM_API_KEY！")

    if provider == "gemini":
        client = OpenAI(
            api_key=api_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        )
        model = "gemini-3.5-flash-lite"
    else:
        client = OpenAI(api_key=api_key)
        model = "gpt-4o-mini"
    return client, model

TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "calculate_parcel_quote",
            "description": "Calculate parcel pricing, DIM weight, cost-to-serve, and gross margin.",
            "parameters": {
                "type": "object",
                "properties": {
                    "length_cm": {"type": "number", "description": "Box length in cm"},
                    "width_cm": {"type": "number", "description": "Box width in cm"},
                    "height_cm": {"type": "number", "description": "Box height in cm"},
                    "actual_weight_kg": {"type": "number", "description": "Actual weight in kg"},
                    "zone": {"type": "string", "enum": ["local", "regional", "remote"]},
                    "is_residential": {"type": "boolean", "description": "True if residential delivery"},
                    "requested_discount_pct": {"type": "number", "description": "Requested discount % on base freight (0-100)"},
                },
                "required": [
                    "length_cm", "width_cm", "height_cm",
                    "actual_weight_kg", "zone", "is_residential", "requested_discount_pct"
                ],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_pricing_policy",
            "description": "Check corporate pricing approval rules based on calculated margin and discount.",
            "parameters": {
                "type": "object",
                "properties": {
                    "gross_margin_pct": {"type": "number"},
                    "requested_discount_pct": {"type": "number"},
                    "annual_volume": {"type": "integer", "description": "Estimated annual parcel volume (0 if unknown)"},
                },
                "required": ["gross_margin_pct", "requested_discount_pct"],
            },
        },
    },
]

TOOL_REGISTRY = {
    "calculate_parcel_quote": calculate_parcel_quote,
    "check_pricing_policy": check_pricing_policy,
}

SYSTEM_PROMPT = """You are a FedEx Canada Revenue Management Pricing Assistant.
Rules you MUST follow strictly:
1. NEVER calculate freight rates, DIM weight, or margins in your head. ALWAYS call `calculate_parcel_quote`.
2. After getting a valid quote (no error), ALWAYS call `check_pricing_policy` before giving a final decision.
3. If the user's request is missing critical inputs (dimensions, weight, zone, residential/commercial, or discount), DO NOT guess or invent values—politely list what is missing and set decision to MISSING_INFO.
4. If a tool returns an error (e.g., negative weight), DO NOT guess—report the validation error clearly and set decision to INVALID_INPUT.
5. In your final response, clearly include:
   - Decision: [AUTO_APPROVE / NEEDS_MANAGER_APPROVAL / REJECT_OR_ESCALATE / MISSING_INFO / INVALID_INPUT]
   - Key numbers (ONLY numbers returned by tools)
   - Concise business explanation for the sales rep.
"""


def run_pricing_agent(user_request: str, max_steps: int = 5) -> dict:
    """运行 Agent 主循环，并返回最终回复 + 完整 Trace 监控日志。"""
    client, model = get_client_and_model()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_request},
    ]

    trace = {
        "input": user_request,
        "model": model,
        "steps": [],
        "final_decision": None,
        "final_answer": "",
        "total_latency_sec": 0.0,
    }
    start_time = time.time()

    for step_idx in range(1, max_steps + 1):
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=TOOLS_SCHEMA,
            tool_choice="auto",
            temperature=0,          )
        msg = response.choices[0].message

        if msg.tool_calls:
            messages.append({
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [tc.model_dump() for tc in msg.tool_calls],
            })

            for tc in msg.tool_calls:
                fn_name = tc.function.name
                try:
                    fn_args = json.loads(tc.function.arguments)
                    fn_result = TOOL_REGISTRY[fn_name](**fn_args)
                except Exception as e:
                    fn_args = tc.function.arguments
                    fn_result = {"error": f"Tool execution failed: {str(e)}"}

                if fn_name == "check_pricing_policy" and "decision" in fn_result:
                    trace["final_decision"] = fn_result["decision"]
                elif fn_name == "calculate_parcel_quote" and "error" in fn_result:
                    trace["final_decision"] = "INVALID_INPUT"

                trace["steps"].append({
                    "step": step_idx,
                    "tool": fn_name,
                    "args": fn_args,
                    "output": fn_result,
                })

                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(fn_result),
                })
        else:
            trace["final_answer"] = msg.content or ""
            if trace["final_decision"] is None:
                if "MISSING_INFO" in trace["final_answer"]:
                    trace["final_decision"] = "MISSING_INFO"
                elif "INVALID_INPUT" in trace["final_answer"]:
                    trace["final_decision"] = "INVALID_INPUT"
            break

    trace["total_latency_sec"] = round(time.time() - start_time, 2)
    return trace


if __name__ == "__main__":
    sample_rfq = (
        "Hi Pricing team, we have an eCommerce prospect shipping 12,000 parcels/year "
        "to remote residential addresses. Each box is 40x30x25 cm and weighs only 2 kg. "
        "Sales wants to offer a 45% discount off base freight to win them from a competitor. "
        "Can we approve this?"
    )
    result = run_pricing_agent(sample_rfq)

    print("\n================ TRACE LOG (排错监控日志) ================")
    print(json.dumps(result["steps"], indent=2, ensure_ascii=False))
    print("\n================ FINAL ANSWER (给销售的回复) ================")
    print(result["final_answer"])
    print(f"\n[Latency: {result['total_latency_sec']}s | Decision: {result['final_decision']}]")
