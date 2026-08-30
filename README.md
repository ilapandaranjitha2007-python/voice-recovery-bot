# Hinglish Voice Recovery Bot — Razorpay AI Buildathon, Track 03: AI Revenue Recovery

A working Hinglish (Hindi-English) voice recovery bot, built for the
**AI Revenue Recovery** track — a third project for this track,
targeting the **Hinglish voice recovery bot** example direction
specifically.

For each overdue payment, it decides whether an automated reminder call
can legally and considerately go out right now, generates the exact
Hinglish script that would be spoken, places the call (via a mock
telephony provider), and records what happened — including capturing a
promise-to-pay when the customer commits to a date on the call.

## Why this satisfies the track's bar

| Requirement | How it's met |
|---|---|
| Detects revenue at risk, executes a bounded recovery workflow | Every record in the queue is routed to exactly one of 5 fixed actions |
| Show measured money recovered / promised across a batch | Rs 8,430.57 promised across 8 captured promises, against Rs 3,25,584.04 total due — see `reports/call_report.md` |
| Compliant escalation | do-not-call is an absolute block; automated calls only go out inside a 9:00-19:00 window; a hard cap on automated attempts hands off to a human agent rather than calling indefinitely |
| Stopping rules | `MAX_CALL_ATTEMPTS = 3`, a 24h cooldown between calls, and the calling-window restriction — all checked *before* any call is placed |
| Audit trail | Every decision — including the full spoken Hinglish script for every placed call — is logged to `reports/audit_log.jsonl` and `reports/call_log.csv` |

## Project structure

```
voice-recovery-bot/
├── scripts.py               # Hinglish call script templates
├── mock_telephony.py           # stand-in for a real voice/TTS provider
├── generate_data.py               # creates the synthetic call queue
├── voice_agent.py                    # gating, script selection, call orchestration
├── app.py                               # FastAPI service exposing the agent over HTTP
├── requirements.txt
├── data/
│   └── call_queue.csv                     # 200 overdue-payment records
└── reports/
    ├── call_report.json                      # machine-readable summary
    ├── call_report.md                        # human-readable summary
    ├── call_log.csv                            # full per-record log incl. script spoken
    └── audit_log.jsonl                          # same log, one JSON object per line
```

## How it works

1. **Scripts** (`scripts.py`): Plain-text Hinglish templates for a first
   reminder, a firmer second reminder, a promise-to-pay confirmation, a
   human-agent handoff message, and a voicemail message — the exact
   lines a TTS engine would speak, kept as readable functions rather than
   a black box.

2. **Telephony** (`mock_telephony.py`): Stands in for a real provider
   (Exotel/Knowlarity/Twilio Voice) with no live calling account needed.
   Call outcomes are deterministic (hash-seeded per record+attempt), so a
   batch run's connect rate and promise rate are reproducible, not
   different every time.

3. **Data** (`generate_data.py`): 200 overdue-payment records, each with
   a masked phone number, prior call-attempt count, a `do_not_call` flag,
   hours since last contact, and a scheduled call hour (0-23) — used to
   exercise the calling-window compliance rule realistically.

4. **Agent** (`voice_agent.py`): For each record, checks gates IN ORDER
   before ever placing a call:
   - `do_not_call` → blocked entirely, no exceptions
   - outside the 9:00-19:00 calling window → held, not called
   - attempt cap (3) already reached → escalated to a human agent
   - contacted within the last 24h → held for cooldown
   
   Only if all four clear does it select a script (first vs. second
   reminder based on attempt number), place the call, and react to the
   outcome — including appending a promise-to-pay confirmation line and
   marking the promise captured when the customer commits on the call.

5. **Service** (`app.py`): `POST /run-call-batch` triggers a fresh run;
   `GET /call-log?outcome=answered_promised` pulls just the calls that
   captured a promise, for handoff to the PTP tracker.

## Setup & running it

```bash
pip install -r requirements.txt

python generate_data.py
python voice_agent.py

# or run it as a service
uvicorn app:app --reload --port 8000
curl -X POST http://127.0.0.1:8000/run-call-batch
curl "http://127.0.0.1:8000/call-log?outcome=answered_promised"
```

## Results (this run)

- **41 of 200 records had a call actually placed** — the rest were
  blocked by one of the three compliance/pacing gates
- **Connect rate: 31.71%** of placed calls (13 of 41)
- **8 promises captured** — 61.54% of connected calls ended in a
  promise-to-pay commitment
- **Rs 8,430.57 promised** on this run
- **116 blocked by the calling-window rule**, **19 by do-not-call**,
  **8 by cooldown**, **16 escalated to a human agent** (attempt cap
  reached) — every gate is exercised and counted, not just theoretical
- ~18,700 records/second

See `reports/call_report.md` for the full breakdown, and `call_log.csv`
for the exact Hinglish script spoken on every placed call.

## What to extend for the actual submission

- Replace `mock_telephony.py` with a real voice provider's calling API
  and a real Hindi/Hinglish TTS engine (e.g. Google Cloud TTS `hi-IN`
  voices, or a provider offering code-mixed Hinglish synthesis directly).
- Add speech-to-text on the customer's spoken response so
  `answered_promised` / `answered_refused` / `answered_callback_requested`
  are detected from what was actually said, not simulated.
- Feed captured promises directly into the [[ptp-tracker]] project's
  `ptp_records.csv` format, closing the loop between the two agents.
- Add a proper timezone-aware calling window per customer's actual
  location instead of a single global 9-19 window.
- Record the 5-minute pitch video and push to a public repo, per the
  submission steps.

## Track alignment note

The bot never places a call outside the compliant window, never calls a
do-not-call customer, and never keeps calling indefinitely — every path
terminates in either a logged call outcome or a clean handoff to a human
agent. The promise-capture logic only marks a promise when the simulated
outcome explicitly represents one; it never infers a promise from an
unanswered or refused call.
