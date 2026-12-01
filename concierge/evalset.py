"""Held-out evaluation set: phrasings that are NOT in the training examples.

Each case: (message, language, expected intent, expected knowledge entry or None).
For out-of-scope questions the expected entry is "HANDOFF": the concierge must
hand off to the host instead of answering.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date

CASES = [
    # English
    ("what's the internet password?", "en", "faq", "wifi"),
    ("when can we arrive on the first day", "en", "faq", "checkin_times"),
    ("do you serve breakfast in the morning", "en", "faq", "breakfast"),
    ("can your cook make us dinner tonight", "en", "faq", "dinner"),
    ("till what time can we swim", "en", "faq", "pool"),
    ("where do we park our car", "en", "faq", "parking"),
    ("is it ok to bring our puppy", "en", "faq", "pets"),
    ("can we play loud music at night", "en", "faq", "smoking_parties"),
    ("we are 7 people, is there an extra mattress", "en", "faq", "capacity"),
    ("how long does it take from mopa airport", "en", "faq", "airport"),
    ("nearest beach?", "en", "faq", "beaches"),
    ("good places to eat around here", "en", "faq", "food_nearby"),
    ("do you rent bikes", "en", "faq", "scooter"),
    ("can someone wash our clothes", "en", "faq", "laundry"),
    ("what happens if there is a power cut", "en", "faq", "power_ac"),
    ("is there a fridge we can use", "en", "faq", "kitchen"),
    ("will i get my money back if i cancel", "en", "faq", "cancellation"),
    ("how much advance do i need to pay", "en", "faq", "payment"),
    ("share the exact address please", "en", "faq", "location"),
    ("is there a gym at the villa", "en", "faq", "HANDOFF"),
    ("do you have a baby cot", "en", "faq", "HANDOFF"),
    ("is the villa free 18 to 20 january", "en", "availability", None),
    ("how much for 2 nights in february", "en", "availability", None),
    ("please reserve 10 to 12 feb for 3 of us", "en", "book", None),
    ("our flight lands at 7am, can we get in before 2", "en", "early_checkin", None),
    ("could we leave at 1 pm instead of 11", "en", "late_checkout", None),
    ("let me speak with a human", "en", "human", None),
    ("good evening", "en", "greeting", None),
    # Hindi (Devanagari and romanised)
    ("इंटरनेट का पासवर्ड बताइए", "hi", "faq", "wifi"),
    ("नाश्ता कितने बजे मिलता है", "hi", "faq", "breakfast"),
    ("पूल कब तक खुला रहता है", "hi", "faq", "pool"),
    ("गाड़ी कहाँ खड़ी करें", "hi", "faq", "parking"),
    ("बुकिंग रद्द करने पर पैसे वापस मिलेंगे?", "hi", "faq", "cancellation"),
    ("parking hai kya", "hi", "faq", "parking"),
    ("beach kitna door hai", "hi", "faq", "beaches"),
    ("kya 15 se 17 jan khali hai", "hi", "availability", None),
    ("मुझे होस्ट से बात करनी है अभी", "hi", "human", None),
    # Spanish
    ("¿tenéis wifi?", "es", "faq", "wifi"),
    ("¿a qué hora tenemos que salir?", "es", "faq", "checkin_times"),
    ("¿se admiten perros?", "es", "faq", "pets"),
    ("¿la playa está lejos?", "es", "faq", "beaches"),
    ("¿dónde podemos comer cerca?", "es", "faq", "food_nearby"),
    ("¿hay gimnasio?", "es", "faq", "HANDOFF"),
    ("¿está libre del 3 al 5 de febrero?", "es", "availability", None),
    ("¿podemos irnos más tarde el último día?", "es", "late_checkout", None),
    # French
    ("le petit-déjeuner est compris ?", "fr", "faq", "breakfast"),
    ("où peut-on se garer ?", "fr", "faq", "parking"),
    ("y a-t-il la climatisation ?", "fr", "faq", "power_ac"),
    ("comment payer la caution ?", "fr", "faq", "payment"),
    ("est-ce libre du 8 au 10 février ?", "fr", "availability", None),
    ("je voudrais réserver du 8 au 10 février pour 2 personnes", "fr", "book", None),
    ("y a-t-il une salle de sport ?", "fr", "faq", "HANDOFF"),
    # German
    ("gibt es frühstück?", "de", "faq", "breakfast"),
    ("darf man im haus rauchen?", "de", "faq", "smoking_parties"),
    ("wie weit ist der strand?", "de", "faq", "beaches"),
    ("kann man einen roller mieten?", "de", "faq", "scooter"),
    ("wie lautet die adresse?", "de", "faq", "location"),
    ("ist es vom 1. bis 3. märz frei?", "de", "availability", None),
    ("können wir schon um 11 uhr einchecken?", "de", "early_checkin", None),
    ("gibt es eine sauna?", "de", "faq", "HANDOFF"),
]


def run_eval(make_engine, cases=None) -> dict:
    """make_engine() -> fresh ConciergeEngine. Returns metrics and per-case rows."""
    cases = CASES if cases is None else cases
    from .engine import ANSWER_THRESHOLD
    from .nlu import detect_language

    eng = make_engine()
    rows = []
    per_lang = defaultdict(lambda: [0, 0])
    for msg, lang, exp_intent, exp_entry in cases:
        got_lang = detect_language(msg)
        intent, conf, _ = eng.classifier.predict(msg)
        entry_ok = None
        got_entry = None
        if exp_intent == "faq":
            hits = eng.retriever.search(msg, k=1)
            if not hits or hits[0].score < ANSWER_THRESHOLD or hits[0].coverage == 0:
                got_entry = "HANDOFF"
            else:
                got_entry = hits[0].id
            entry_ok = got_entry == exp_entry
        ok = (intent == exp_intent) and (entry_ok in (None, True))
        per_lang[lang][0] += ok
        per_lang[lang][1] += 1
        rows.append({"message": msg, "lang": lang, "lang_ok": got_lang == lang, "expected_intent": exp_intent,
                     "intent": intent, "intent_ok": intent == exp_intent, "expected_entry": exp_entry,
                     "entry": got_entry, "entry_ok": entry_ok, "pass": ok})
    n = len(rows)
    faq_rows = [r for r in rows if r["entry_ok"] is not None]
    oos = [r for r in faq_rows if r["expected_entry"] == "HANDOFF"]
    return {
        "cases": n,
        "overall": sum(r["pass"] for r in rows) / n,
        "language": sum(r["lang_ok"] for r in rows) / n,
        "intent": sum(r["intent_ok"] for r in rows) / n,
        "retrieval": sum(r["entry_ok"] for r in faq_rows if r["expected_entry"] != "HANDOFF") / max(1, len(faq_rows) - len(oos)),
        "handoff": sum(r["entry_ok"] for r in oos) / max(1, len(oos)),
        "per_language": {k: v[0] / v[1] for k, v in per_lang.items()},
        "rows": rows,
    }

# Held-out TEST cases: written after development finished and run once,
# with no tuning afterwards. These are the numbers reported in the README.
TEST_CASES = [
    ("can i get the wifi details", "en", "faq", "wifi"),
    ("what time should we vacate the room", "en", "faq", "checkin_times"),
    ("is breakfast free or extra", "en", "faq", "breakfast"),
    ("are dogs allowed inside", "en", "faq", "pets"),
    ("how many cars can we park", "en", "faq", "parking"),
    ("is there a washing machine", "en", "faq", "laundry"),
    ("does the ac run on backup", "en", "faq", "power_ac"),
    ("any restaurants walking distance", "en", "faq", "food_nearby"),
    ("do you provide towels for the beach", "en", "faq", "HANDOFF"),
    ("is the property free from 3 to 6 march", "en", "availability", None),
    ("i'd like to book 14-16 march for 2 adults", "en", "book", None),
    ("can we stay a bit later on checkout day", "en", "late_checkout", None),
    ("वाईफाई पासवर्ड क्या है", "hi", "faq", "wifi"),
    ("क्या पालतू कुत्ता ला सकते हैं", "hi", "faq", "pets"),
    ("scooter kiraye pe milega kya", "hi", "faq", "scooter"),
    ("¿cuál es la dirección exacta?", "es", "faq", "location"),
    ("¿se puede cocinar en la villa?", "es", "faq", "kitchen"),
    ("¿hay taxi desde el aeropuerto?", "es", "faq", "airport"),
    ("quelle est la politique de remboursement ?", "fr", "faq", "cancellation"),
    ("on peut fumer dans le jardin ?", "fr", "faq", "smoking_parties"),
    ("y a-t-il un sèche-cheveux ?", "fr", "faq", "HANDOFF"),
    ("gibt es eine küche?", "de", "faq", "kitchen"),
    ("wie bezahle ich die anzahlung?", "de", "faq", "payment"),
    ("ich möchte mit jemandem sprechen", "de", "human", None),
    ("gibt es einen fitnessraum?", "de", "faq", "HANDOFF"),
]
