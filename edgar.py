"""
EDGAR API layer — all SEC data fetching lives here.
No display or AI logic. Returns plain Python dicts so a web backend
can import this directly without touching the CLI code.
"""

import re
import requests
from concurrent.futures import ThreadPoolExecutor
from bs4 import BeautifulSoup

EDGAR_HEADERS = {"User-Agent": "sec-analyzer/1.0 owen@sleuthco.ai"}

# How many of each filing type to pull per depth setting
DEPTH_CONFIG = {
    "quick":    {"10-K": 1, "10-Q": 4, "8-K": 5},
    "standard": {"10-K": 2, "10-Q": 4, "8-K": 10},
    "deep":     {"10-K": 5, "10-Q": 8, "8-K": 20},
}

# Safe character limit before we try section extraction (~125k tokens)
MAX_CHARS = 500_000


def get_cik(ticker: str) -> tuple[str, str]:
    """Resolve a ticker symbol to (cik, company_name). Raises ValueError if not found."""
    resp = requests.get(
        "https://www.sec.gov/files/company_tickers.json",
        headers=EDGAR_HEADERS,
        timeout=10,
    )
    resp.raise_for_status()
    for entry in resp.json().values():
        if entry["ticker"].upper() == ticker.upper():
            return str(entry["cik_str"]), entry["title"]
    raise ValueError(f"Ticker '{ticker}' not found in SEC EDGAR database.")


def get_filings_metadata(cik: str, depth: str) -> list[dict]:
    """
    Pull the list of filings from EDGAR for the given depth preset.
    Returns a list of dicts with form, date, accession, primary_doc, cik.
    """
    limits = DEPTH_CONFIG[depth]
    url = f"https://data.sec.gov/submissions/CIK{cik.zfill(10)}.json"
    resp = requests.get(url, headers=EDGAR_HEADERS, timeout=10)
    resp.raise_for_status()

    recent = resp.json().get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    dates = recent.get("filingDate", [])
    accessions = recent.get("accessionNumber", [])
    primary_docs = recent.get("primaryDocument", [])

    counts = {k: 0 for k in limits}
    filings = []
    total_cap = sum(limits.values())  # hard ceiling matching DEPTH_CONFIG totals

    for form, date, acc, doc in zip(forms, dates, accessions, primary_docs):
        if len(filings) >= total_cap:
            break
        if form not in limits:          # exact match only — skips 8-K/A, 10-K/A, etc.
            continue
        if counts[form] >= limits[form]:
            continue
        if not doc:                     # skip filings with no primary document
            continue
        counts[form] += 1
        filings.append({
            "form": form,
            "date": date,
            "accession": acc,
            "primary_doc": doc,
            "cik": cik,
        })

    return filings


def download_filing(filing: dict) -> dict:
    """
    Download one filing document and return its text.
    Handles HTML stripping, whitespace cleanup, and oversized documents.
    Always returns the original filing dict plus: text, url, truncated, error.
    """
    acc_nodash = filing["accession"].replace("-", "")
    doc = filing["primary_doc"]
    url = f"https://www.sec.gov/Archives/edgar/data/{filing['cik']}/{acc_nodash}/{doc}"

    try:
        resp = requests.get(url, headers=EDGAR_HEADERS, timeout=60)
        resp.raise_for_status()

        if doc.lower().endswith((".htm", ".html")):
            soup = BeautifulSoup(resp.content, "html.parser")
            text = soup.get_text(separator="\n", strip=True)
        else:
            text = resp.text

        # Collapse runs of blank lines and excess spaces
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r" {3,}", " ", text)

        truncated = False
        if len(text) > MAX_CHARS:
            extracted = _extract_key_sections(text)
            text = extracted if extracted else text[:MAX_CHARS]
            truncated = True

        return {**filing, "text": text, "url": url, "truncated": truncated, "error": None}

    except Exception as exc:
        return {**filing, "text": "", "url": url, "truncated": False, "error": str(exc)}


def _extract_key_sections(text: str) -> str | None:
    """
    For 10-Ks too large for the context window, pull out the sections
    that matter most: Risk Factors and MD&A. Returns None if not found.
    """
    # Patterns for the two most signal-rich sections of a 10-K
    risk_pat = re.compile(
        r"(ITEM\s+1A[\.\s—–\-]+RISK\s+FACTORS.+?)(?=ITEM\s+[12][B]?\b)",
        re.IGNORECASE | re.DOTALL,
    )
    mda_pat = re.compile(
        r"(ITEM\s+7[\.\s—–\-]+MANAGEMENT[’\']?S\s+DISCUSSION.+?)(?=ITEM\s+[78]A?\b)",
        re.IGNORECASE | re.DOTALL,
    )

    sections = []
    for pat in (risk_pat, mda_pat):
        m = pat.search(text)
        if m:
            sections.append(m.group(1)[:200_000])

    if not sections:
        return None

    combined = "\n\n---\n\n".join(sections)
    return combined[:MAX_CHARS]


def fetch_all_filings(cik: str, depth: str) -> list[dict]:
    """
    Full pipeline: get metadata, then download all documents in parallel.
    Returns list of filing dicts with text included.
    """
    metadata = get_filings_metadata(cik, depth)
    with ThreadPoolExecutor(max_workers=8) as executor:
        return list(executor.map(download_filing, metadata))
