#!/usr/bin/env python3
"""
SEC Filing Analyzer CLI

Usage:
  python analyze.py AAPL
  python analyze.py NVDA --depth quick
  python analyze.py GS   --depth deep

Depth presets:
  quick    — 1 x 10-K, 4 x 10-Q, 5 x 8-K  (fast snapshot)
  standard — 2 x 10-K, 4 x 10-Q, 10 x 8-K (default)
  deep     — 5 x 10-K, 8 x 10-Q, 20 x 8-K (multi-year arc)
"""

import argparse

from rich.console import Console

from edgar import get_cik, fetch_all_filings
from llm import analyze_all_documents, synthesize
from report import display_report, save_report

console = Console()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Analyze SEC filings for a company using Claude AI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  python analyze.py AAPL                  standard analysis\n"
            "  python analyze.py AAPL --depth quick    fast recent snapshot\n"
            "  python analyze.py GS   --depth deep     5-year deep dive\n"
        ),
    )
    parser.add_argument("ticker", help="Stock ticker symbol (e.g. AAPL, NVDA, GS)")
    parser.add_argument(
        "--depth",
        choices=["quick", "standard", "deep"],
        default="standard",
        help="How far back to look (default: standard)",
    )
    args = parser.parse_args()
    ticker = args.ticker.upper()

    # ── Step 1: Resolve ticker to company ─────────────────────────────────────
    console.print(f"\n[dim]Looking up {ticker} in SEC EDGAR…[/dim]")
    try:
        cik, company_name = get_cik(ticker)
    except ValueError as exc:
        console.print(f"[red]Error: {exc}[/red]")
        return

    console.print(f"Found: [bold]{company_name}[/bold]  (CIK {cik})")

    # ── Step 2: Download all filings in parallel ───────────────────────────────
    with console.status("[dim]Downloading filings in parallel…[/dim]"):
        filings = fetch_all_filings(cik, args.depth)

    good = [f for f in filings if not f.get("error")]
    bad  = [f for f in filings if f.get("error")]

    if bad:
        console.print(f"[yellow]Warning: {len(bad)} filing(s) failed to download.[/yellow]")
    console.print(f"[dim]Downloaded {len(good)} filing(s) successfully.[/dim]")

    if not good:
        console.print("[red]No filings could be downloaded. Check your internet connection and try again.[/red]")
        return

    # ── Step 3: Analyze each filing in parallel (one Claude call per doc) ─────
    console.print(f"[dim]Analyzing {len(good)} document(s) with Claude in parallel…[/dim]")
    analyses = analyze_all_documents(good)

    # ── Step 4: Synthesize into final report (one Claude call) ────────────────
    with console.status("[dim]Synthesizing findings into report…[/dim]"):
        report = synthesize(ticker, company_name, args.depth, analyses)

    # ── Step 5: Display in terminal + save to file ────────────────────────────
    display_report(ticker, company_name, report, filings)
    saved_path = save_report(ticker, company_name, report, filings)
    console.print(f"[dim]Report saved → {saved_path}[/dim]\n")


if __name__ == "__main__":
    main()
