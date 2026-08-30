"""
voice_agent.py
----------------
The Hinglish voice recovery bot for the AI Revenue Recovery track. For
each overdue-payment record, decides whether to place an automated
Hinglish reminder call right now, generates the exact script that would
be spoken, "places" the call via the mock telephony provider, and
records the outcome — all gated by calling-window compliance, a
do-not-call flag, a contact cooldown, and a hard cap on automated
attempts before handing off to a human agent.

Bounded action set:
    PLACE_CALL, NO_ACTION_DO_NOT_CALL, NO_ACTION_OUTSIDE_CALLING_HOURS,
    NO_ACTION_COOLDOWN, ESCALATE_TO_HUMAN_AGENT

Compliance gates (checked BEFORE a call is ever placed):
    - do_not_call blocks the record entirely — no call, ever.
    - CALLING_WINDOW: automated recovery calls only go out 9:00-19:00
      (a TRAI-style calling-hours guideline for commercial calls).
    - COOLDOWN_HOURS: minimum gap between call attempts on the same
      record, so the bot can't hammer the same number repeatedly.

Stopping rule:
    - MAX_CALL_ATTEMPTS automated calls per record. After that, every
      further contact attempt is handed to a human agent instead of
      another automated call — the bot does not keep calling forever.
"""

import json
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import scripts
from mock_telephony import place_call

DATA_DIR = Path(__file__).parent / "data"
REPORTS_DIR = Path(__file__).parent / "reports"

MAX_CALL_ATTEMPTS = 3
COOLDOWN_HOURS = 24
CALLING_WINDOW_START = 9   # 9 AM
CALLING_WINDOW_END = 19    # 7 PM


@dataclass
class CallDecision:
    record_id: str
    customer_name: str
    amount_due: float
    action: str
    reason: str
    script_spoken: str
    call_outcome: str
    promise_captured: bool
    promised_amount: float
    timestamp: str


class VoiceRecoveryAgent:
    def __init__(self, data_dir: Path = DATA_DIR):
        self.data_dir = data_dir

    def load(self) -> pd.DataFrame:
        return pd.read_csv(self.data_dir / "call_queue.csv")

    def run_batch(self) -> tuple[dict, list[CallDecision]]:
        start = time.time()
        df = self.load()
        decisions = [self._decide(row) for _, row in df.iterrows()]
        elapsed = time.time() - start
        summary = self._summarize(df, decisions, elapsed)
        self._write_reports(summary, decisions)
        return summary, decisions

    def _no_call(self, row, action, reason) -> CallDecision:
        return CallDecision(
            record_id=row["record_id"], customer_name=row["customer_name"],
            amount_due=float(row["amount_due"]), action=action, reason=reason,
            script_spoken="", call_outcome="not_attempted", promise_captured=False,
            promised_amount=0.0, timestamp=datetime.now(timezone.utc).isoformat(),
        )

    def _decide(self, row) -> CallDecision:
        if bool(row["do_not_call"]):
            return self._no_call(row, "NO_ACTION_DO_NOT_CALL",
                                 "Customer is on the do-not-call list — no automated call permitted")

        hour = int(row["scheduled_call_hour"])
        if not (CALLING_WINDOW_START <= hour < CALLING_WINDOW_END):
            return self._no_call(row, "NO_ACTION_OUTSIDE_CALLING_HOURS",
                                 f"Scheduled call hour {hour:02d}:00 falls outside the compliant "
                                 f"{CALLING_WINDOW_START}:00-{CALLING_WINDOW_END}:00 calling window")

        attempts = int(row["call_attempt_count"])
        if attempts >= MAX_CALL_ATTEMPTS:
            return self._no_call(row, "ESCALATE_TO_HUMAN_AGENT",
                                 f"Automated call cap reached ({attempts}/{MAX_CALL_ATTEMPTS}) — "
                                 f"handing off to a human collections agent instead of calling again")

        if float(row["hours_since_last_call"]) < COOLDOWN_HOURS:
            return self._no_call(row, "NO_ACTION_COOLDOWN",
                                 f"Contacted within the last {COOLDOWN_HOURS}h — holding this call to avoid over-contacting")

        # All gates cleared — place the call
        name = row["customer_name"]
        amount = float(row["amount_due"])
        days_overdue = int(row["days_overdue"])

        if attempts == 0:
            script = scripts.first_reminder(name, amount, f"{days_overdue} din pehle")
        else:
            script = scripts.second_reminder(name, amount, days_overdue)

        result = place_call(row["record_id"], attempts + 1, row["phone_number_masked"])

        promise_captured = False
        promised_amount = 0.0
        final_script = script
        if result.outcome == "answered_promised":
            promised_date_label = "agle 5 dinon mein"
            final_script = script + " " + scripts.promise_confirmation(name, amount, promised_date_label)
            promise_captured = True
            promised_amount = amount
        elif result.outcome == "answered_callback_requested":
            final_script = script + " Theek hai, hum aapko baad mein callback karenge."
        elif result.outcome in ("no_answer", "busy"):
            final_script = scripts.voicemail_message(name, amount)

        reason = f"Call attempt #{attempts + 1}, outcome: {result.outcome}, duration: {result.duration_seconds}s"

        return CallDecision(
            record_id=row["record_id"], customer_name=name, amount_due=amount,
            action="PLACE_CALL", reason=reason, script_spoken=final_script,
            call_outcome=result.outcome, promise_captured=promise_captured,
            promised_amount=promised_amount, timestamp=datetime.now(timezone.utc).isoformat(),
        )

    def _summarize(self, df: pd.DataFrame, decisions: list[CallDecision], elapsed: float) -> dict:
        total_amount_due = round(float(df["amount_due"].sum()), 2)
        calls_placed = [d for d in decisions if d.action == "PLACE_CALL"]

        action_counts = {}
        outcome_counts = {}
        for d in decisions:
            action_counts[d.action] = action_counts.get(d.action, 0) + 1
        for d in calls_placed:
            outcome_counts[d.call_outcome] = outcome_counts.get(d.call_outcome, 0) + 1

        connected = sum(1 for d in calls_placed if d.call_outcome.startswith("answered"))
        promises = [d for d in decisions if d.promise_captured]
        promised_amount_total = round(sum(d.promised_amount for d in promises), 2)

        connect_rate = round(connected / len(calls_placed), 4) if calls_placed else 0.0
        promise_rate_among_connected = round(len(promises) / connected, 4) if connected else 0.0

        return {
            "run_timestamp": datetime.now(timezone.utc).isoformat(),
            "record_count": len(df),
            "total_amount_due": total_amount_due,
            "calls_placed": len(calls_placed),
            "calls_connected": connected,
            "connect_rate": connect_rate,
            "promises_captured": len(promises),
            "promise_rate_among_connected_calls": promise_rate_among_connected,
            "total_promised_amount": promised_amount_total,
            "action_counts": action_counts,
            "call_outcome_counts": outcome_counts,
            "compliance_blocked_do_not_call": action_counts.get("NO_ACTION_DO_NOT_CALL", 0),
            "compliance_blocked_outside_hours": action_counts.get("NO_ACTION_OUTSIDE_CALLING_HOURS", 0),
            "cooldown_blocked": action_counts.get("NO_ACTION_COOLDOWN", 0),
            "escalated_to_human": action_counts.get("ESCALATE_TO_HUMAN_AGENT", 0),
            "processing_time_seconds": round(elapsed, 4),
            "throughput_records_per_second": round(len(df) / elapsed, 1) if elapsed > 0 else float("inf"),
        }

    def _write_reports(self, summary: dict, decisions: list[CallDecision]):
        REPORTS_DIR.mkdir(exist_ok=True)
        (REPORTS_DIR / "call_report.json").write_text(json.dumps(summary, indent=2))

        decisions_df = pd.DataFrame([asdict(d) for d in decisions])
        decisions_df.to_csv(REPORTS_DIR / "call_log.csv", index=False)

        with open(REPORTS_DIR / "audit_log.jsonl", "w") as f:
            for d in decisions:
                f.write(json.dumps(asdict(d)) + "\n")

        md = [
            "# Voice Recovery Bot — Call Report\n",
            f"Run: {summary['run_timestamp']}\n",
            f"- Records in queue: {summary['record_count']}",
            f"- Total amount due: Rs {summary['total_amount_due']:,.2f}",
            f"- Calls placed: {summary['calls_placed']}",
            f"- **Connect rate: {summary['connect_rate']*100:.2f}%**",
            f"- **Promises captured: {summary['promises_captured']}** "
            f"({summary['promise_rate_among_connected_calls']*100:.2f}% of connected calls)",
            f"- **Total amount promised: Rs {summary['total_promised_amount']:,.2f}**",
            f"- Blocked by do-not-call: {summary['compliance_blocked_do_not_call']}",
            f"- Blocked by calling-hours compliance: {summary['compliance_blocked_outside_hours']}",
            f"- Blocked by cooldown: {summary['cooldown_blocked']}",
            f"- Escalated to human agent (attempt cap reached): {summary['escalated_to_human']}",
            f"- Processing time: {summary['processing_time_seconds']}s "
            f"({summary['throughput_records_per_second']} records/sec)\n",
            "## Call outcomes (of calls actually placed)",
        ]
        for outcome, count in sorted(summary["call_outcome_counts"].items(), key=lambda x: -x[1]):
            md.append(f"- `{outcome}`: {count}")
        md.append("\nSee `call_log.csv` for the full per-record log, including the exact script spoken on each call.")
        (REPORTS_DIR / "call_report.md").write_text("\n".join(md))


if __name__ == "__main__":
    agent = VoiceRecoveryAgent()
    summary, decisions = agent.run_batch()
    print(json.dumps(summary, indent=2))
    print(f"\n{len(decisions)} decisions written to reports/call_log.csv and reports/audit_log.jsonl")

    print("\n--- Example calls ---")
    shown = 0
    for d in decisions:
        if d.action == "PLACE_CALL" and shown < 3:
            print(f"\n[{d.call_outcome}] {d.record_id} ({d.customer_name}, Rs {d.amount_due:,.2f}):")
            print(f"  \"{d.script_spoken}\"")
            shown += 1
