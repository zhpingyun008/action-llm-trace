#!/usr/bin/env python3
"""
Eve LLM Trace — Main Entry Point
Traces LLM API calls, computes metrics, and posts reports.
"""

import json
import os
import sys
import time
import httpx

from trackers.token_tracker import TokenUsage, ModelPricing, trace_llm_call


def load_config():
    return {
        "github_token": os.environ.get("INPUT_GITHUB_TOKEN", ""),
        "api_key": os.environ.get("INPUT_API_KEY", ""),
        "api_endpoint": os.environ.get("INPUT_API_ENDPOINT", ""),
        "models": [m.strip() for m in os.environ.get("INPUT_MODEL", "gpt-4,gpt-3.5-turbo,claude-3").split(",") if m.strip()],
        "mode": os.environ.get("INPUT_MODE", "report"),
        "output_format": os.environ.get("INPUT_OUTPUT_FORMAT", "markdown"),
        "alert_error_rate": float(os.environ.get("INPUT_ALERT_THRESHOLD_ERROR_RATE", "5")),
        "alert_latency_ms": float(os.environ.get("INPUT_ALERT_THRESHOLD_LATENCY_MS", "5000")),
        "alert_cost_usd": float(os.environ.get("INPUT_ALERT_THRESHOLD_COST_USD", "10.00")),
        "repo": os.environ.get("GITHUB_REPOSITORY", ""),
        "run_id": os.environ.get("GITHUB_RUN_ID", ""),
    }


def probe_llm_endpoints(config):
    """Make sample calls to each configured LLM endpoint and trace results."""
    traces = []
    endpoint = config.get("api_endpoint") or "https://api.openai.com/v1/chat/completions"

    # Determine which model to use based on endpoint
    model = config["models"][0] if config["models"] else "gpt-4"

    # Make a small test call to each model
    for model_name in config["models"]:
        trace = trace_llm_call(
            endpoint=endpoint,
            api_key=config["api_key"],
            model=model_name,
            messages=[
                {"role": "user", "content": "Hello! This is a trace test. Respond with just 'OK'."}
            ],
            max_tokens=10,
        )
        traces.append(trace)
        # Small delay to avoid rate limits
        time.sleep(0.5)

    return traces


def compute_metrics(traces):
    """Compute aggregate metrics from trace data."""
    if not traces:
        return {
            "total_calls": 0,
            "total_input_tokens": 0,
            "total_output_tokens": 0,
            "total_tokens": 0,
            "avg_latency_ms": 0,
            "p50_latency_ms": 0,
            "p95_latency_ms": 0,
            "p99_latency_ms": 0,
            "error_rate": 0,
            "total_errors": 0,
            "estimated_cost": 0.0,
            "alerts": [],
        }

    latencies = []
    total_input_tokens = 0
    total_output_tokens = 0
    errors = 0
    model_costs = {}

    for t in traces:
        if t.get("error"):
            errors += 1
        else:
            latencies.append(t.get("latency_ms", 0))
            total_input_tokens += t.get("input_tokens", 0)
            total_output_tokens += t.get("output_tokens", 0)
            model = t.get("model", "unknown")
            cost = ModelPricing.estimate_cost(model, t.get("input_tokens", 0), t.get("output_tokens", 0))
            model_costs[model] = model_costs.get(model, 0.0) + cost

    total_tokens = total_input_tokens + total_output_tokens
    total_calls = len(traces)
    error_rate = (errors / total_calls * 100) if total_calls > 0 else 0
    avg_latency = sum(latencies) / len(latencies) if latencies else 0
    total_cost = sum(model_costs.values())

    sorted_latencies = sorted(latencies)
    p50 = sorted_latencies[len(sorted_latencies) // 2] if sorted_latencies else 0
    p95 = sorted_latencies[int(len(sorted_latencies) * 0.95)] if len(sorted_latencies) >= 20 else (sorted_latencies[-1] if sorted_latencies else 0)
    p99 = sorted_latencies[int(len(sorted_latencies) * 0.99)] if len(sorted_latencies) >= 100 else (sorted_latencies[-1] if sorted_latencies else 0)

    alerts = []
    if error_rate > 0:
        alerts.append(f"⚠️ **{error_rate:.1f}%** of calls returned errors")
    if avg_latency > 5000:
        alerts.append(f"🐢 Average latency **{avg_latency:.0f}ms** exceeds 5s threshold")
    if total_cost > 10.0:
        alerts.append(f"💰 Estimated cost **${total_cost:.2f}** exceeds $10.00 threshold")
    if not alerts:
        alerts.append("✅ All metrics within normal thresholds")

    return {
        "total_calls": total_calls,
        "total_input_tokens": total_input_tokens,
        "total_output_tokens": total_output_tokens,
        "total_tokens": total_tokens,
        "avg_latency_ms": round(avg_latency, 2),
        "p50_latency_ms": p50,
        "p95_latency_ms": p95,
        "p99_latency_ms": p99,
        "error_rate": round(error_rate, 2),
        "total_errors": errors,
        "estimated_cost": round(total_cost, 4),
        "model_costs": {k: round(v, 4) for k, v in model_costs.items()},
        "alerts": alerts,
        "traces": traces,
    }


def format_markdown_report(metrics):
    """Format metrics into a markdown report."""
    header = "## 🧠 Eve LLM Trace Report\n\n"
    header += f"**Total Calls:** {metrics['total_calls']}  \n"
    header += f"**Error Rate:** {metrics['error_rate']}%  \n\n"

    alerts_section = "### 🔔 Alerts\n\n"
    for alert in metrics["alerts"]:
        alerts_section += f"- {alert}\n"
    alerts_section += "\n"

    usage_section = (
        "### 📊 Usage Summary\n\n"
        f"| Metric | Value |\n"
        f"|--------|-------|\n"
        f"| Input Tokens | {metrics['total_input_tokens']:,} |\n"
        f"| Output Tokens | {metrics['total_output_tokens']:,} |\n"
        f"| **Total Tokens** | **{metrics['total_tokens']:,}** |\n"
        f"| Avg Latency | {metrics['avg_latency_ms']:.0f} ms |\n"
        f"| P50 Latency | {metrics['p50_latency_ms']:.0f} ms |\n"
        f"| P95 Latency | {metrics['p95_latency_ms']:.0f} ms |\n"
        f"| Errors | {metrics['total_errors']} / {metrics['total_calls']} ({metrics['error_rate']}%) |\n\n"
    )

    cost_section = "### 💰 Estimated Cost\n\n"
    for model, cost in metrics.get("model_costs", {}).items():
        cost_section += f"- **{model}:** ${cost:.4f}\n"
    cost_section += f"\n**Total: ${metrics['estimated_cost']:.4f}**\n\n"

    per_call_section = "### 📋 Per-Call Details\n\n"
    for i, t in enumerate(metrics.get("traces", [])):
        status = "✅" if not t.get("error") else "❌"
        latency = t.get("latency_ms", 0)
        tokens = t.get("input_tokens", 0) + t.get("output_tokens", 0)
        model = t.get("model", "unknown")
        error_msg = f" — {t['error']}" if t.get("error") else ""
        per_call_section += f"{status} **Call #{i+1}** ({model}): {latency:.0f}ms, {tokens} tokens{error_msg}\n"

    return header + alerts_section + usage_section + cost_section + per_call_section


def post_trace_report(config, body):
    """Post the trace report as a workflow annotation or PR comment."""
    headers = {
        "Authorization": f"Bearer {config['github_token']}",
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "eve-llm-trace",
        "Content-Type": "application/json",
    }

    repo = config["repo"]
    run_id = config["run_id"]

    # Post as a check run annotation
    if config["mode"] == "log" or not config["repo"]:
        # Just print workflow annotations
        print(body)
        print(f"trace-report=inline")
        return

    # Post as issue comment on current PR if we can find one
    check_url = f"https://api.github.com/repos/{repo}/actions/runs/{run_id}"
    with httpx.Client() as client:
        try:
            resp = client.get(check_url, headers=headers, timeout=30)
            resp.raise_for_status()
            run_data = resp.json()
            pr_number = None
            if run_data.get("pull_requests"):
                pr_number = run_data["pull_requests"][0].get("number")

            if pr_number:
                comment_url = f"https://api.github.com/repos/{repo}/issues/{pr_number}/comments"
                payload = {"body": body}
                post_resp = client.post(comment_url, headers=headers, json=payload, timeout=30)
                post_resp.raise_for_status()
                print(f"trace-report={post_resp.json().get('html_url', '')}")
                return
        except Exception as e:
            print(f"::debug ::Could not post PR comment: {e}")

    # Fallback: write to summary
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "w") as f:
            f.write(body)
        print(f"trace-report={summary_path}")

    print(body)


def main():
    config = load_config()

    if not config["api_key"]:
        print("::error ::Missing required input: api-key")
        sys.exit(1)

    print(f"::debug::LLM Trace - Models: {config['models']}, Mode: {config['mode']}")

    # Run traces
    traces = probe_llm_endpoints(config)

    # Compute metrics
    metrics = compute_metrics(traces)

    # Output workflow-level summary
    print(f"total-calls={metrics['total_calls']}")
    print(f"total-tokens={metrics['total_tokens']}")
    print(f"estimated-cost={metrics['estimated_cost']}")
    print(f"error-rate={metrics['error_rate']}")

    # Format and post report
    report = format_markdown_report(metrics)
    post_trace_report(config, report)

    # Print notices for alerts
    for alert in metrics["alerts"]:
        if alert.startswith("⚠"):
            print(f"::warning ::{alert}")
        elif alert.startswith("🐢") or alert.startswith("💰"):
            print(f"::notice ::{alert}")
        else:
            print(f"::debug ::{alert}")

    print(f"::notice ::LLM Trace complete. {metrics['total_calls']} calls traced, ${metrics['estimated_cost']:.4f} estimated cost.")


if __name__ == "__main__":
    main()
