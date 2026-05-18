"""
FastAPI web backend for the SEC Filing Analyzer.

Run with:
  uvicorn api:app --reload

Then open http://localhost:8000 in your browser.
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from edgar import get_cik, fetch_all_filings
from llm import analyze_all_documents, synthesize
from report import save_report

app = FastAPI(title="SEC Filing Analyzer")

# Allow the frontend (running on a different port) to talk to this server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AnalyzeRequest(BaseModel):
    ticker: str
    depth: str = "standard"


class AnalyzeResponse(BaseModel):
    ticker: str
    company_name: str
    depth: str
    report: str
    filings_analyzed: int
    saved_path: str


@app.get("/")
def root():
    return {"status": "ok", "message": "SEC Filing Analyzer API is running."}


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze(req: AnalyzeRequest):
    ticker = req.ticker.strip().upper()

    if req.depth not in ("quick", "standard", "deep"):
        raise HTTPException(status_code=400, detail="depth must be quick, standard, or deep")

    # Step 1: Resolve ticker
    try:
        cik, company_name = get_cik(ticker)
    except ValueError:
        raise HTTPException(status_code=404, detail=f"Ticker '{ticker}' not found in SEC EDGAR.")

    # Step 2: Download filings
    filings = fetch_all_filings(cik, req.depth)
    good = [f for f in filings if not f.get("error")]

    if not good:
        raise HTTPException(status_code=502, detail="No filings could be downloaded.")

    # Step 3: Analyze each filing
    analyses = analyze_all_documents(good)

    # Step 4: Synthesize report
    report = synthesize(ticker, company_name, req.depth, analyses)

    # Step 5: Save to file
    saved_path = save_report(ticker, company_name, report, filings)

    return AnalyzeResponse(
        ticker=ticker,
        company_name=company_name,
        depth=req.depth,
        report=report,
        filings_analyzed=len(good),
        saved_path=str(saved_path),
    )
