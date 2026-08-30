"""
scripts.py
------------
Hinglish (Hindi-English mix) call scripts for the voice recovery bot.
These are the exact lines a TTS engine would speak — kept as plain text
templates here so they're easy for a reviewer (or a real TTS pipeline)
to read and swap out per language/tone.

Escalation level determines tone: level 1 is a polite courtesy reminder,
level 2 is firmer, level 3 offers a human agent handoff instead of
another automated call — the bot never keeps escalating tone
indefinitely on its own.
"""

def first_reminder(name: str, amount: float, due_date: str) -> str:
    return (
        f"Namaste {name} ji, main Razorpay Recovery Assistant bol raha hoon. "
        f"Aapka Rs {amount:,.0f} ka payment {due_date} ko due tha jo abhi tak "
        f"pending hai. Kripya jald se jald apna payment complete kar lijiye. "
        f"Agar aapne already pay kar diya hai, to is call ko ignore kar sakte hain. "
        f"Dhanyavaad."
    )


def second_reminder(name: str, amount: float, days_overdue: int) -> str:
    return (
        f"Namaste {name} ji, yeh ek reminder call hai. Aapka Rs {amount:,.0f} ka "
        f"payment {days_overdue} din se pending hai. Please jaldi se payment "
        f"complete karein taaki koi extra charges ya service disruption na ho. "
        f"Agar aapko kisi tarah ki madad chahiye, to bataiye."
    )


def promise_confirmation(name: str, amount: float, promised_date: str) -> str:
    return (
        f"Dhanyavaad {name} ji. Humne note kar liya hai ki aap Rs {amount:,.0f} "
        f"ka payment {promised_date} tak complete kar denge. Hum aapko ek "
        f"reminder bhejenge us date se pehle. Aapka time dene ke liye shukriya."
    )


def human_agent_offer(name: str) -> str:
    return (
        f"Namaste {name} ji, aapka case ab humare collections team ko "
        f"transfer kiya jaa raha hai kyunki humein aapka feedback chahiye. "
        f"Hamara agent jald hi aapse contact karega."
    )


def voicemail_message(name: str, amount: float) -> str:
    return (
        f"Namaste {name} ji, yeh Razorpay Recovery Assistant se ek message hai. "
        f"Aapka Rs {amount:,.0f} ka payment pending hai. Kripya callback karein "
        f"ya apni Razorpay app check karein. Dhanyavaad."
    )
