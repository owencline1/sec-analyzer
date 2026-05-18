# SEC Filing Analyzer

An AI-powered CLI that reads a company's SEC filings — 10-Ks, 10-Qs, and 8-Ks — across time and produces a structured research report: financial trajectory, risk evolution, management credibility, and an overall assessment.

Built to be extended into a web app.

---

## What It Does

For a given ticker, it:

1. Pulls filing metadata from the SEC EDGAR API
2. Downloads the full text of each filing in parallel
3. Runs one Claude analysis call per document simultaneously
4. Runs a final synthesis call to produce a cross-temporal research report
5. Displays the report in the terminal and saves it as a Markdown file in `reports/`

---

## Depth Presets

| Flag | 10-Ks | 10-Qs | 8-Ks | Best for |
|------|-------|-------|------|----------|
| `--depth quick` | 1 | 4 | 5 | Fast snapshot of current state |
| `--depth standard` | 2 | 4 | 10 | Default — good balance |
| `--depth deep` | 5 | 8 | 20 | Slow-moving sectors, long-arc analysis |

---

## Prerequisites

- Python 3.10 or higher
- An [Anthropic API key](https://console.anthropic.com)

---

## Installation

**1. Clone the repo**
```bash
git clone https://github.com/OwenCline1/sec-analyzer.git
cd sec-analyzer
```

**2. Install dependencies**
```bash
pip install -r requirements.txt
```

**3. Set your API key**

PowerShell:
```powershell
$env:ANTHROPIC_API_KEY = "your-key-here"
```

macOS / Linux:
```bash
export ANTHROPIC_API_KEY="your-key-here"
```

---

## Usage

```bash
# Standard analysis (2 x 10-K, 4 x 10-Q, 10 x 8-K)
python analyze.py AAPL

# Quick snapshot
python analyze.py NVDA --depth quick

# 5-year deep dive
python analyze.py GS --depth deep
```

Reports are saved automatically to the `reports/` folder as `TICKER_YYYY-MM-DD.md`.

---

## How It Works

```
Ticker input
    │
    ▼
Resolve to CIK (SEC EDGAR)
    │
    ▼
Fetch filing list (based on depth preset)
    │
    ▼
Download all documents in parallel ──► [filing 1] [filing 2] [filing 3] ...
    │                                        │           │           │
    │                                   Claude call  Claude call  Claude call  (parallel)
    │                                        │           │           │
    ▼                                        ▼           ▼           ▼
Collect all analyses ◄──────────────────────────────────────────────
    │
    ▼
Synthesis Claude call (reads all analyses, writes final report)
    │
    ▼
Display in terminal + save to reports/
```

---

## Project Structure

```
sec-analyzer/
├── analyze.py       # CLI entry point and orchestration
├── edgar.py         # All SEC EDGAR fetching logic
├── llm.py           # All Claude API calls
├── report.py        # Terminal display and file saving
├── requirements.txt
└── reports/         # Generated reports (gitignored)
```

The code is intentionally split this way so that a web backend (e.g. FastAPI) can import `edgar.py` and `llm.py` directly without touching the CLI layer.

---

## Dependencies

| Package | Purpose |
|---------|---------|
| `anthropic` | Claude API client |
| `requests` | HTTP calls to SEC EDGAR |
| `rich` | Terminal formatting |
| `beautifulsoup4` | HTML parsing for SEC filing documents |

---

## Limitations

- **Context window** — 10-Ks for large companies (Apple, Goldman) can exceed Claude's context limit. When this happens, the analyzer automatically extracts the Risk Factors and MD&A sections rather than the full document.
- **EDGAR rate limits** — the SEC requests a max of 10 requests/second. This tool is well within that for normal use.
- **Not investment advice** — this tool summarizes public filings. It does not predict stock performance.
