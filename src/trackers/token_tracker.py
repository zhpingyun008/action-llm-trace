#!/usr/bin/env python3
"""
Eve LLM Trace — Token Usage Tracker
Models, pricing, and LLM call instrumentation.
"""

import time
import httpx


# Standard OpenAI/ChatGPT token-to-cost mapping
MODEL_PRICING = {
    # OpenAI
    "gpt-4": {"input": 0.03, "output": 0.06},         # per 1K tokens
    "gpt-4-32k": {"input": 0.06, "output": 0.12},
    "gpt-4-turbo": {"input": 0.01, "output": 0.03},
    "gpt-4o": {"input": 0.005, "output": 0.015},
    "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
    "gpt-3.5-turbo": {"input": 0.0015, "output": 0.002},
    "gpt-3.5-turbo-16k": {"input": 0.003, "output": 0.004},
    "o1-preview": {"input": 0.015, "output": 0.06},
    "o1-mini": {"input": 0.003, "output": 0.012},
    # Anthropic
    "claude-3-opus": {"input": 0.015, "output": 0.075},
    "claude-3-sonnet": {"input": 0.003, "output": 0.015},
    "claude-3-haiku": {"input": 0.00025, "output": 0.00125},
    "claude-3.5-sonnet": {"input": 0.003, "output": 0.015},
    # DeepSeek
    "deepseek-chat": {"input": 0.00014, "output": 0.00028},
    "deepseek-coder": {"input": 0.00014, "output": 0.00028},
    # Google
    "gemini-pro": {"input": 0.0005, "output": 0.0015},
    "gemini-1.5-pro": {"input": 0.0035, "output": 0.0105},
    "gemini-1.5-flash": {"input": 0.00035, "output": 0.00105},
    # Meta
    "llama-3-70b": {"input": 0.00065, "output": 0.00087},
    "llama-3-8b": {"input": 0.00005, "output": 0.00008},
    # Mistral
    "mistral-large": {"input": 0.002, "output": 0.006},
    "mistral-medium": {"input": 0.0027, "output": 0.0081},
    "mistral-small": {"input": 0.001, "output": 0.003},
}


class ModelPricing:
    """Handle model pricing lookups and cost estimation."""

    @staticmethod
    def get_pricing(model: str) -> dict:
        """Get pricing for a model, falling back to a generic rate."""
        # Exact match
        model_lower = model.lower()
        if model_lower in MODEL_PRICING:
            return MODEL_PRICING[model_lower]

        # Fuzzy match by prefix
        for key, price in MODEL_PRICING.items():
            if model_lower.startswith(key) or key.startswith(model_lower):
                return price

        # Default pricing (GPT-4-ish)
        return {"input": 0.03, "output": 0.06}

    @staticmethod
    def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
        """Estimate the cost of a call in USD."""
        pricing = ModelPricing.get_pricing(model)
        input_cost = (input_tokens / 1000) * pricing["input"]
        output_cost = (output_tokens / 1000) * pricing["output"]
        return input_cost + output_cost


class TokenUsage:
    """Track token usage for a single LLM call."""

    def __init__(self, model: str, input_tokens: int, output_tokens: int, latency_ms: float, error: str = None):
        self.model = model
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.total_tokens = input_tokens + output_tokens
        self.latency_ms = latency_ms
        self.error = error
        self.estimated_cost = ModelPricing.estimate_cost(model, input_tokens, output_tokens)

    def to_dict(self):
        return {
            "model": self.model,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
            "latency_ms": self.latency_ms,
            "error": self.error,
            "estimated_cost": self.estimated_cost,
        }


def trace_llm_call(endpoint: str, api_key: str, model: str, messages: list, max_tokens: int = 100) -> dict:
    """Make an LLM API call and return a trace record (tokens, latency, errors)."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0.7,
    }

    start_time = time.time()
    error = None
    input_tokens = 0
    output_tokens = 0

    try:
        with httpx.Client(timeout=30) as client:
            response = client.post(endpoint, headers=headers, json=payload)
            latency_ms = (time.time() - start_time) * 1000

            if response.status_code == 200:
                data = response.json()
                usage = data.get("usage", {})
                input_tokens = usage.get("prompt_tokens", usage.get("input_tokens", 0))
                output_tokens = usage.get("completion_tokens", usage.get("output_tokens", 0))
                # Fallback: estimate from content
                if not input_tokens and not output_tokens:
                    input_tokens = sum(len(m.get("content", "").split()) for m in messages) * 1.3
                    output_tokens = len(data.get("choices", [{}])[0].get("message", {}).get("content", "").split()) * 1.3
            else:
                error = f"HTTP {response.status_code}: {response.text[:200]}"
                latency_ms = (time.time() - start_time) * 1000

        return {
            "model": model,
            "input_tokens": int(input_tokens),
            "output_tokens": int(output_tokens),
            "total_tokens": int(input_tokens) + int(output_tokens),
            "latency_ms": round(latency_ms, 2),
            "error": error,
            "estimated_cost": ModelPricing.estimate_cost(model, input_tokens, output_tokens),
        }

    except httpx.TimeoutException:
        latency_ms = (time.time() - start_time) * 1000
        return {
            "model": model,
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
            "latency_ms": round(latency_ms, 2),
            "error": "timeout",
            "estimated_cost": 0.0,
        }
    except Exception as e:
        latency_ms = (time.time() - start_time) * 1000
        return {
            "model": model,
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
            "latency_ms": round(latency_ms, 2),
            "error": str(e),
            "estimated_cost": 0.0,
        }
