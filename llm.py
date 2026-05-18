"""
Claude API layer — all AI calls live here.
No display, no I/O. Returns strings and dicts so a web backend
can import this directly.

Architecture:
  - One analyze_document() call per filing (Haiku, parallel, prompt-cached system prompt)
  - One synthesize() call at the end to produce the final report (Sonnet)
"""

import time
import anthropic
from concurrent.futures import ThreadPoolExecutor
from rich.console import Console

console = Console()
client = anthropic.Anthropic(max_retries=2)
DOCUMENT_MODEL = "claude-haiku-4-5"    # cheap extraction pass — one call per filing
SYNTHESIS_MODEL = "claude-sonnet-4-6"  # reasoning pass — one call total


def analyze_document(filing: dict) -> dict:
    """
    Run one Claude call on a single filing.
    Returns the original filing dict plus an 'analysis' key.
    Retries up to 4 times on rate limit errors with increasing waits.
    """
    if filing.get("error"):
        return {**filing, "analysis": f"[Download failed: {filing['error']}]"}

    if not filing.get("text"):
        return {**filing, "analysis": "[No text content retrieved.]"}

    truncation_note = (
        "\n[Note: This document exceeded the size limit. "
        "The Risk Factors and MD&A sections were extracted for analysis.]"
        if filing.get("truncated") else ""
    )

    user_content = (
        f"Analyze this {filing['form']} SEC filing dated {filing['date']}.{truncation_note}\n\n"
        f"--- FILING TEXT ---\n{filing['text']}"
    )

    for attempt in range(5):
        try:
            msg = client.messages.create(
                model=DOCUMENT_MODEL,
                max_tokens=1500,
                system=[
                    {
                        "type": "text",
                        "text": (
                            "You are a financial analyst specializing in SEC filings. "
                            "Extract key information precisely and flag anything unusual. "
                            "Be factual and specific — cite numbers, quote management language, note changes.\n\n"
                            "For every filing, provide a structured analysis with these sections:\n\n"
                            "**Financial Highlights**\n"
                            "Key revenue, profit, margin, and cash flow figures. Use exact numbers where available.\n\n"
                            "**Risk Factors**\n"
                            "Notable risks mentioned. Flag anything that appears new, removed, or intensified compared to what a prior filing might have said.\n\n"
                            "**Management Tone**\n"
                            "Is management confident, cautious, or defensive? Quote specific language that reveals tone.\n\n"
                            "**Forward Guidance**\n"
                            "Any forward-looking statements, targets, or guidance given.\n\n"
                            "**Red Flags**\n"
                            "Anything concerning: write-downs, restatements, auditor notes, liquidity warnings, unusual items.\n\n"
                            "**Positive Signals**\n"
                            "Credible growth drivers, margin expansion, competitive wins, or other strengths cited.\n\n"
                            "Be specific. Cite numbers. Keep each section to 3-5 bullet points."
                        ),
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                messages=[{"role": "user", "content": user_content}],
            )
            return {**filing, "analysis": msg.content[0].text.strip()}
        except anthropic.RateLimitError:
            if attempt == 4:
                return {**filing, "analysis": "[Rate limit exceeded after 5 attempts. Try --depth quick or wait a minute and retry.]"}
            wait = 30 * (attempt + 1)  # 30s, 60s, 90s, 120s
            console.print(f"  [yellow]Rate limit hit — waiting {wait}s before retry {attempt + 2}/5…[/yellow]")
            time.sleep(wait)
        except Exception as exc:
            return {**filing, "analysis": f"[Analysis failed: {exc}]"}


def analyze_all_documents(filings: list[dict]) -> list[dict]:
    """
    Dispatch one Claude call per filing in parallel (tier 2+).
    Falls back gracefully via per-call retry if a rate limit is hit.
    """
    with ThreadPoolExecutor(max_workers=6) as executor:
        return list(executor.map(analyze_document, filings))


def synthesize(ticker: str, company_name: str, depth: str, analyses: list[dict]) -> str:
    """
    Final synthesis call. Reads all per-document analyses (oldest first)
    and produces the full research report.
    """
    # Sort oldest to newest so Claude reads the arc of change correctly
    sorted_analyses = sorted(analyses, key=lambda x: x.get("date", ""))

    doc_blocks = []
    for f in sorted_analyses:
        header = f"### {f['form']} — {f['date']}"
        if f.get("truncated"):
            header += " *(key sections only)*"
        doc_blocks.append(f"{header}\n\n{f['analysis']}")

    combined = "\n\n---\n\n".join(doc_blocks)

    prompt = f"""You have individual analyses of {len(analyses)} SEC filings for {company_name} ({ticker}).
The depth setting was '{depth}'. Filings are ordered oldest to newest below.

{combined}

---

Write a comprehensive research report. Use this exact structure:

## Executive Summary
2-3 sentences. What is the single most important thing to know about this company's current trajectory?

## Financial Trajectory
How have revenue, margins, and cash flow trended across the filing period?
Use specific numbers. Is the trend improving, deteriorating, or stable?

## Risk Evolution
Which risks are new since the earliest filing? Which are recurring? Which have disappeared?
What does the overall risk trend suggest about the business?

## Management Credibility
How consistent and accurate has management's tone and guidance been over time?
Have they delivered on what they said? Any patterns of over-promising?

## Red Flags
The most concerning signals across all filings, ranked by severity. Be direct.

## Positive Signals
The most credible strengths and growth drivers that appear across multiple filings.

## Overall Assessment
A frank, clear-eyed view of where this company appears headed based solely on these filings.
Identify the single biggest risk and the single biggest opportunity.
Do not give investment advice."""

    msg = client.messages.create(
        model=SYNTHESIS_MODEL,
        max_tokens=8000,
        system=(
            "You are a senior financial analyst writing an institutional research report. "
            "Be direct, specific, and willing to call out problems clearly. "
            "Your reader is informed but not a specialist. No investment advice."
        ),
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.content[0].text.strip()
