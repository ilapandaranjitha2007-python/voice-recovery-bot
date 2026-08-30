"""
generate_data.py
-----------------
Generates a synthetic batch of 200 overdue-payment records with the
extra state a VOICE recovery bot specifically needs: a masked phone
number, prior call attempt count, do-not-call flag, and the hour of day
the call would be placed (to test calling-window compliance).

Output: data/call_queue.csv
"""

import numpy as np
import pandas as pd
from pathlib import Path

RNG = np.random.default_rng(53)
N_RECORDS = 200

FIRST_NAMES = ["Priya", "Rahul", "Ananya", "Vikram", "Sneha", "Arjun", "Divya",
               "Karan", "Neha", "Rohan", "Pooja", "Aditya", "Meera", "Suresh"]


def main():
    rows = []
    for i in range(N_RECORDS):
        name = RNG.choice(FIRST_NAMES)
        amount_due = round(float(np.clip(RNG.lognormal(7.0, 0.9), 200, 45_000)), 2)
        days_overdue = int(RNG.integers(1, 45))
        call_attempt_count = int(RNG.integers(0, 4))
        do_not_call = bool(RNG.choice([0, 1], p=[0.91, 0.09]))
        hours_since_last_call = float(RNG.uniform(0, 96))
        # Hour of day this call would be placed, 0-23 — used to test the
        # 9am-7pm calling-window compliance rule (TRAI-style guideline
        # for automated commercial calls).
        scheduled_call_hour = int(RNG.integers(0, 24))
        phone_last4 = int(RNG.integers(1000, 9999))

        rows.append({
            "record_id": f"call_{i:05d}",
            "customer_name": name,
            "phone_number_masked": f"+91-XXXXX-{phone_last4}",
            "amount_due": amount_due,
            "days_overdue": days_overdue,
            "call_attempt_count": call_attempt_count,
            "do_not_call": do_not_call,
            "hours_since_last_call": hours_since_last_call,
            "scheduled_call_hour": scheduled_call_hour,
            "promise_captured": False,
            "promised_date": "",
        })

    df = pd.DataFrame(rows).sample(frac=1, random_state=53).reset_index(drop=True)

    out_dir = Path(__file__).parent / "data"
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / "call_queue.csv"
    df.to_csv(out_path, index=False)

    print(f"Generated {len(df)} call queue records -> {out_path}")
    print(f"Total amount due: Rs {df['amount_due'].sum():,.2f}")
    print(f"do_not_call flagged: {df['do_not_call'].sum()}")
    outside_hours = ((df['scheduled_call_hour'] < 9) | (df['scheduled_call_hour'] >= 19)).sum()
    print(f"Scheduled outside the 9am-7pm calling window: {outside_hours}")


if __name__ == "__main__":
    main()
