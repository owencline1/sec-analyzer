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

## Example Output

Running `python analyze.py PLTR` produces a report saved to `reports/PLTR_2026-05-18_14-30-00.md` (ticker + date + time, so every run creates a new file). Here's a real excerpt from a standard-depth PLTR run:

---

> **Executive Summary**
>
> Palantir has executed one of the more striking financial turnarounds visible in this filing set, moving from deep operating losses in 2022 to $1.18 billion in quarterly revenue and $477 million in net income by Q3 2025, with operating cash flow running at nearly $1.4 billion on a nine-month basis. The company's AI Platform (AIP) appears to be driving genuine demand acceleration — revenue growth has re-rated from roughly 17% in late 2023 to 63% by Q3 2025 and 85% by Q1 2026 — but this trajectory now rests on an increasingly concentrated dependency on U.S. government spending at a moment when that spending is explicitly flagged as under political pressure. The gap between exceptional near-term execution and the structural fragility of the customer base is the central tension investors must resolve.

---

Each report covers:

- **Executive Summary** — the single most important thing to know right now
- **Financial Trajectory** — revenue, margins, and cash flow trends with exact numbers
- **Risk Evolution** — which risks are new, recurring, or gone
- **Management Credibility** — has management delivered on what they promised?
- **Red Flags** — the most concerning signals, ranked by severity
- **Positive Signals** — credible strengths that appear across multiple filings
- **Overall Assessment** — a frank view of where the company is headed

---

## Depth Presets

| Flag | 10-Ks | 10-Qs | 8-Ks | Total filings | Typical runtime |
|------|-------|-------|------|---------------|-----------------|
| `--depth quick` | 1 | 4 | 5 | 10 | ~1-2 min |
| `--depth standard` | 2 | 4 | 10 | 16 | ~2-3 min |
| `--depth deep` | 5 | 8 | 20 | 33 | ~3-6 min |

---

## Prerequisites

### 1. Python 3.10 or higher

Check if you have it:
```powershell
python --version
```

If you see `Python 3.10.x` or higher, you're good. If not, download it from [python.org](https://www.python.org/downloads/). During installation on Windows, check the box that says **"Add Python to PATH"**.

### 2. An Anthropic API Key (Tier 2 required)

This tool runs one Claude API call per filing simultaneously. To do that without hitting rate limits, you need a **Tier 2 Anthropic API account**.

**How to get one:**

1. Go to [console.anthropic.com](https://console.anthropic.com) and create an account
2. Add a payment method under **Billing**
3. Make a one-time purchase of at least **$40 in credits** — this automatically upgrades your account to Tier 2, which raises your rate limit high enough for parallel analysis
4. Go to **API Keys** and click **Create Key**
5. Copy the key — you won't be able to see it again

> **Why Tier 2?** The default Tier 1 account allows 30,000 tokens per minute. A standard-depth run sends 16 API calls at once, which exceeds that limit and causes errors. Tier 2 raises the limit enough to handle parallel calls without issue. The $40 minimum is a one-time credit purchase, not a subscription — it rolls over and is only spent when you actually use the API.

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

> If `pip` doesn't work, try `pip3 install -r requirements.txt`

**3. Set your API key**

PowerShell (Windows):
```powershell
$env:ANTHROPIC_API_KEY = "your-key-here"
```

macOS / Linux:
```bash
export ANTHROPIC_API_KEY="your-key-here"
```

> Note: this only lasts for the current terminal session. To make it permanent on Windows, search for "Environment Variables" in the Start menu and add it there.

---

## Usage

```bash
# Standard analysis (2 x 10-K, 4 x 10-Q, 10 x 8-K) — good default
python analyze.py AAPL

# Quick snapshot — fastest, good for a first look
python analyze.py NVDA --depth quick

# Deep dive — best for slow-moving sectors or long-arc analysis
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
    │                                  Haiku call   Haiku call   Haiku call  (parallel)
    │                                        │           │           │
    ▼                                        ▼           ▼           ▼
Collect all analyses ◄──────────────────────────────────────────────
    │
    ▼
Sonnet synthesis call (reads all analyses, writes final report)
    │
    ▼
Display in terminal + save to reports/
```

Each filing is analyzed by Claude Haiku (fast, cheap extraction). The final report is written by Claude Sonnet (stronger reasoning across all documents).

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
