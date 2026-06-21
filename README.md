# Eve LLM Trace

> Track, monitor, and analyze your LLM API usage — right inside GitHub Actions.

[![GitHub Marketplace](https://img.shields.io/badge/Marketplace-Eve%20LLM%20Trace-blue?logo=github)](https://github.com/marketplace/actions/eve-llm-trace)

## Features

- **Token Usage Tracking** — Count input/output tokens per model and provider
- **Latency Monitoring** — Track P50/P95/P99 response times
- **Error Rate Analysis** — Detect API failures, rate limits, and timeouts
- **Cost Estimation** — Real-time cost calculations per model pricing
- **Alert Thresholds** — Automatic warnings when usage exceeds limits
- **GitHub Integration** — Post trace reports to PRs, issues, or workflow summaries

## Usage

### Free Plan (1,000 calls/month)

```yaml
# .github/workflows/llm-trace.yml
name: LLM Trace
on:
  pull_request:
    types: [opened, synchronize]

jobs:
  trace:
    runs-on: ubuntu-latest
    steps:
      - uses: yestin-eve/action-llm-trace@v1
        with:
          github-token: ${{ secrets.GITHUB_TOKEN }}
          api-key: ${{ secrets.OPENAI_API_KEY }}
```

### Pro Plan (unlimited + advanced analytics)

```yaml
- uses: yestin-eve/action-llm-trace@v1
  with:
    github-token: ${{ secrets.GITHUB_TOKEN }}
    api-key: ${{ secrets.OPENAI_API_KEY }}
    mode: report
    alert-threshold-error-rate: 2
    alert-threshold-latency-ms: 3000
    alert-threshold-cost-usd: 50.00
```

## Inputs

| Input | Required | Default | Description |
|-------|----------|---------|-------------|
| `github-token` | ✅ | `${{ github.token }}` | GitHub token |
| `api-key` | ✅ | — | LLM provider API key to trace |
| `api-endpoint` | ❌ | — | Custom API endpoint |
| `model` | ❌ | `gpt-4,gpt-3.5-turbo,claude-3` | Models to trace |
| `mode` | ❌ | `report` | `report` or `log` |
| `output-format` | ❌ | `markdown` | `markdown` or `json` |
| `alert-threshold-error-rate` | ❌ | `5` | Alert if error rate > N% |
| `alert-threshold-latency-ms` | ❌ | `5000` | Alert if avg latency > N ms |
| `alert-threshold-cost-usd` | ❌ | `10.00` | Alert if cost > $N |

## Pricing

| Plan | Monthly Calls | Features |
|------|--------------|----------|
| **Free** | 1,000/month | Basic traces, markdown reports |
| **Pro** ($29/mo) | Unlimited | Advanced analytics, JSON export, custom thresholds, multi-model, historical trends |

## Outputs

| Output | Description |
|--------|-------------|
| `trace-report` | URL to the trace report |
| `total-calls` | Total LLM calls tracked |
| `total-tokens` | Total tokens consumed |
| `estimated-cost` | Estimated cost (USD) |
| `error-rate` | Error rate (%) |

## License

MIT — see [LICENSE](LICENSE).
