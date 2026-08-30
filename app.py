"""
app.py
--------
FastAPI service exposing the Hinglish voice recovery bot.

Run:
    uvicorn app:app --reload --port 8000

Endpoints:
    POST /run-call-batch   -- runs the bot over the call queue, returns the summary
    GET  /call-log          -- per-record call log from the last run
    GET  /health
"""

import pandas as pd
from fastapi import FastAPI, HTTPException

from voice_agent import VoiceRecoveryAgent, REPORTS_DIR

app = FastAPI(title="Razorpay Buildathon — Hinglish Voice Recovery Bot", version="0.1.0")
agent = VoiceRecoveryAgent()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/run-call-batch")
def run_call_batch():
    try:
        summary, decisions = agent.run_batch()
    except FileNotFoundError as e:
        raise HTTPException(status_code=400, detail=f"Source data not found: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return summary


@app.get("/call-log")
def get_call_log(action: str | None = None, outcome: str | None = None, limit: int = 100):
    path = REPORTS_DIR / "call_log.csv"
    if not path.exists():
        raise HTTPException(status_code=404, detail="No batch run yet. POST /run-call-batch first.")
    df = pd.read_csv(path)
    if action:
        df = df[df["action"] == action]
    if outcome:
        df = df[df["call_outcome"] == outcome]
    return {"count": len(df), "calls": df.head(limit).to_dict(orient="records")}
