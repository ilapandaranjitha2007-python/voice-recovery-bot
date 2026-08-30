# Architecture

```
┌───────────────────────┐   ┌───────────────────────┐
│  generate_data.py         │   │  scripts.py                │
│  call_queue.csv              │   │  Hinglish templates:          │
│  (200 records: phone,          │   │   first_reminder,               │
│   attempts, do_not_call,         │   │   second_reminder,                │
│   scheduled_call_hour)             │   │   promise_confirmation,             │
└────────────┬──────────────────┘   │   human_agent_offer,                  │
             │                        │   voicemail_message                     │
             │                        └───────────────┬───────────────────────┘
             ▼                                          │
┌──────────────────────────────────────────────────────┴────┐
│  VoiceRecoveryAgent._decide()  (voice_agent.py)                  │
│                                                                      │
│  1. do_not_call?             -> NO_ACTION_DO_NOT_CALL (absolute)      │
│  2. outside 9:00-19:00?       -> NO_ACTION_OUTSIDE_CALLING_HOURS         │
│  3. attempts >= MAX (3)?       -> ESCALATE_TO_HUMAN_AGENT                   │
│  4. within COOLDOWN (24h)?      -> NO_ACTION_COOLDOWN                         │
│  5. all clear:                                                                   │
│       select script by attempt # -> mock_telephony.place_call()                    │
│       react to outcome:                                                              │
│         answered_promised      -> append promise_confirmation,                          │
│                                     promise_captured = True                                │
│         answered_callback        -> append callback acknowledgement                          │
│         no_answer / busy           -> replace with voicemail_message                            │
└────────────┬─────────────────────────────────────────────────────┘
             │
             ▼
┌──────────────────────────┐
│  mock_telephony.place_call() │
│  hash-seeded deterministic     │
│  outcome (answered/no_answer/    │
│  busy/invalid/refused/callback)    │
└──────────────────────────┘
             │
   ┌─────────┴──────────┐
   ▼                      ▼
┌─────────────────┐   ┌──────────────────────────┐
│ call_report.json /  │   │ call_log.csv /              │
│ .md                    │   │ audit_log.jsonl                │
│ (connect rate, promise  │   │ (one row per record, incl.       │
│  rate, gate counts)       │   │  full spoken script + outcome)    │
└─────────────────┘   └──────────────────────────┘
             ▲
             │ exposed over HTTP by
┌────────────┴───────────┐
│  FastAPI app.py            │
│  POST /run-call-batch         │
│  GET  /call-log                 │
└───────────────────────┘
```

## Design decisions worth calling out in the pitch

- **Compliance gates run strictly before any call is placed, in a fixed
  order.** `do_not_call` is checked first and is absolute — nothing
  downstream can override it. The calling-window check comes next, so a
  customer who's both do-not-call AND scheduled outside hours is
  reported as blocked by do-not-call (the more absolute reason), not
  double-counted. This ordering is a real design decision worth
  defending if asked.

- **Escalation, not indefinite retry, is the outcome of hitting the
  attempt cap.** A serial no-answer or busy signal doesn't mean "try
  again forever" — after 3 automated attempts, the record goes to a
  human agent. This mirrors the same stopping-rule pattern used in the
  [[revenue-recovery-agent]] and [[ptp-tracker]] projects for this track,
  applied here to voice specifically.

- **The script actually spoken is logged verbatim, not just the call
  outcome.** For a voice bot, "what was said" is the artifact a reviewer
  (or a compliance team) would want to audit — this project logs the
  full, exact Hinglish text for every placed call, including the
  promise-confirmation line appended when a promise is captured.

- **Promise capture is tied strictly to the simulated outcome, never
  inferred.** `promise_captured` is only ever set True when
  `mock_telephony`'s outcome is literally `answered_promised` — a
  refused or unanswered call can never accidentally register as a
  promise, which matters once real speech-to-text replaces the
  simulation and outcome detection becomes probabilistic in its own right.

- **Deterministic, hash-seeded call outcomes.** Same reasoning as the
  other Revenue Recovery projects in this set: a batch run's connect
  rate and promise rate need to be the same number every time this is
  re-run, or the reported metrics aren't trustworthy.
