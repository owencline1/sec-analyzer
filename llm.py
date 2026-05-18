"""
Claude API layer — all AI calls live here.
No display, no I/O. Returns strings and dicts so a web backend
can import this directly.

Architecture:
  - One analyze_document() call per filing (run in parallel by the caller)
  - One synthesize() call at the end to produce the final report
"""

import anthropic
from concurrent.futures import ThreadPoolExecutor

client = anthropic.Anthropic()
MODEL = "claude-sonnet-4-6"


def analyze_document(filing: dict) -> dict:
    """
    Run one Claude call on a single filing.
    Returns the original filing dict plus an 'analysis' key.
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

    prompt = f"""Analyze this {filing['form']} SEC filing dated {filing['date']}.{truncation_note}

Provide a structured analysis with these sections:

**Financial Highlights**
Key revenue, profit, margin, and cash flow figures. Use exact numbers where available.

**Risk Factors**
Notable risks mentioned. Flag anything that appears new, removed, or intensified compared to what a prior filing might have said.

**Management Tone**
Is management confident, cautious, or defensive? Quote specific language that reveals tone.

**Forward Guidance**
Any forward-looking statements, targets, or guidance given.

**Red Flags**
Anything concerning: write-downs, restatements, auditor notes, liquidity warnings, unusual items.

**Positive Signals**
Credible growth drivers, margin expansion, competitive wins, or other strengths cited.

Be specific. Cite numbers. Keep each section to 3-5 bullet points.

--- FILING TEXT ---
{filing['text']}"""

    msg = client.messages.create(
        model=MODEL,
        max_tokens=1500,
        system=(
            "You are a financial analyst specializing in SEC filings. "
            "Extract key information precisely and flag anything unusual. "
            "Be factual and specific — cite numbers, quote management language, note changes."
        ),
        messages=[{"role": "user", "content": prompt}],
    )
    return {**filing, "analysis": msg.content[0].text.strip()}


def analyze_all_documents(filings: list[dict]) -> list[dict]:
    """Dispatch one Claude call per filing, all running in parallel."""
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
        model=MODEL,
        max_tokens=2500,
        system=(
            "You are a senior financial analyst writing an institutional research report. "
            "Be direct, specific, and willing to call out problems clearly. "
            "Your reader is informed but not a specialist. No investment advice."
        ),
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.content[0].text.strip()
