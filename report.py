"""
Display and save layer — all output formatting lives here.
No fetching, no AI calls. A web backend would replace this file
with a FastAPI response instead of Rich terminal output.
"""

from datetime import datetime
from pathlib import Path

from rich.console import Console
from rich.markdown import Markdown
from rich.rule import Rule

console = Console()
REPORTS_DIR = Path(__file__).parent / "reports"


def display_report(
    ticker: str,
    company_name: str,
    report: str,
    filings: list[dict],
) -> None:
    console.print()
    console.print(Rule(f"[bold cyan]{ticker} — {company_name}[/bold cyan]"))

    good = [f for f in filings if not f.get("error")]
    bad = [f for f in filings if f.get("error")]

    filing_summary = "  ".join(f"{f['form']} {f['date']}" for f in good)
    console.print(f"[dim]Filings analyzed: {filing_summary}[/dim]")
    if bad:
        console.print(f"[yellow]  ({len(bad)} filing(s) could not be downloaded)[/yellow]")

    console.print()
    console.print(Markdown(report))


def save_report(
    ticker: str,
    company_name: str,
    report: str,
    filings: list[dict],
) -> Path:
    REPORTS_DIR.mkdir(exist_ok=True)
    now = datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    timestamp = now.strftime("%Y-%m-%d_%H-%M-%S")
    path = REPORTS_DIR / f"{ticker}_{timestamp}.md"

    filing_lines = "\n".join(
        f"- {f['form']} ({f['date']})"
        + (" — key sections only" if f.get("truncated") else "")
        + (" — **download failed**" if f.get("error") else "")
        for f in filings
    )

    content = (
        f"# {company_name} ({ticker}) — SEC Filing Analysis\n\n"
        f"Generated: {date_str}\n\n"
        f"## Filings Analyzed\n\n{filing_lines}\n\n"
        f"---\n\n{report}\n"
    )

    path.write_text(content, encoding="utf-8")
    return path
