# F Labs AI Search & `/llms.txt` Auditor (GitHub Action)

Zero-dependency GitHub Action that audits your website's **AI Search Readiness (GEO)** on every push, PR, or scheduled CI run:

- **`/llms.txt`** presence & markdown link density (30 pts)
- **`/robots.txt`** AI crawler permissions (`GPTBot`, `ClaudeBot`, `PerplexityBot`, `OAI-SearchBot`) (25 pts)
- **`/sitemap.xml`** valid XML check (15 pts)
- **Structured Metadata** (`<title>`, `<meta name="description">`, OpenGraph, `JSON-LD`) (30 pts)

Outputs a clean Markdown report directly into your GitHub Actions **Job Summary**.

## Quick Start

```yaml
name: AI Search Readiness Check
on:
  push:
    branches: [main]
  schedule:
    - cron: '0 9 * * 1'

jobs:
  audit:
    runs-on: ubuntu-latest
    steps:
      - name: Audit AI Search & /llms.txt
        uses: fungfungfung/flabs-ai-search-audit-action@v1
        with:
          url: 'https://example.com'
          min-score: '60'
          fail-on-error: 'false'
```

## Inputs

| Input | Required | Default | Description |
| --- | --- | --- | --- |
| `url` | Yes | — | Public website URL to audit |
| `min-score` | No | `60` | Minimum score (`0-100`) before failing |
| `fail-on-error` | No | `false` | Fail workflow if `score < min-score` |

## Outputs

| Output | Description |
| --- | --- |
| `score` | AI Search Readiness score (`0-100`) |
| `grade` | Letter grade (`A-F`) |
| `has-llms-txt` | `true` / `false` |

## Free Tools & Batch Scaling

- **Auto-generate `/llms.txt` free**: https://eu-compliance-suite-api-w9d7.vercel.app/llms-gen
- **Full 5-in-1 Site Audit (Schema, Headers, WCAG, EU)**: https://eu-compliance-suite-api-w9d7.vercel.app/site-audit
- **Batch scan 500+ URLs via API / MCP (`$0.01/site`)**: https://apify.com/deft_pumice/ai-search-llms-auditor

## License

MIT — built by F Labs.
