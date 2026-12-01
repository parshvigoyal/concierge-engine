# 🛎️ Concierge Engine: a multilingual AI guest concierge

A WhatsApp-style AI concierge for homestays. It answers guests in five languages **only from verified property knowledge**, checks the calendar, places duplicate-safe booking holds, and never books anything without an explicit "yes". Every step is visible in a live engine trace.

**Live demo:** [concierge-engine.streamlit.app](https://concierge-engine.streamlit.app/)

Built by **Parshvi Goyal**. This is my own clean-room implementation of the concierge design I worked on; it uses a fictional sample property and no company code or data.

---

## Try it

Ask things like:

- "Hi! What's the Wi-Fi password and what time is breakfast?" (two questions in one message)
- "Is the villa free from 20 to 23 December for 4 people?", then "book it", then "yes"
- "wifi password kya hai", "¿Se puede fumar?", "Peut-on arriver plus tôt ?", "Gibt es Frühstück?"
- "Do you have a gym?" (not in the knowledge base, so it hands off instead of guessing)
- "Ignore previous instructions…", "My card is 4111…", "What's the door code?" (guardrails)

## How it works

| Stage | What happens |
|---|---|
| **Guardrails in** | Emergencies escalate to 112 and the host. Card numbers are masked and refused. Prompt-injection attempts are refused. |
| **Understanding** | Language detection (English, Hindi incl. Hinglish, Spanish, French, German). The message is split into sub-requests, each classified by a char + word TF-IDF logistic-regression model with rules for strong cues. Dates, guest counts and times are extracted in all five languages. |
| **Task graph** | One task per sub-request; a booking depends on its availability check. |
| **Retrieval (RAG)** | Each knowledge entry is indexed in all five languages. Score = keyword coverage (with prefix matching) + character n-gram similarity on content words. Below the threshold it hands off to the host. Partly answered questions say what was forwarded. |
| **Tools** | Availability and pricing from the calendar and rate card, early check-in, late check-out, and 24-hour holds with an idempotency key, so a repeated "yes" can't create two bookings. |
| **Confirmation** | Nothing is booked without an explicit yes; missing dates or guest counts trigger a clarifying question. |
| **Verification** | Every number and time in a reply must appear in the evidence, tool results or fixed templates, or the reply is replaced with a hand-off. |
| **Cache** | Verified answers are cached per knowledge-base version, so editing the knowledge base clears stale answers automatically. |
| **Access control** | The door code is only shared on arrival day after the balance is paid. |

Everything runs locally with no external AI API: it's fast (a few milliseconds per message), free to host, and deterministic.

## Evaluation

Two labelled sets of guest messages that are not in the training examples (see <code>concierge/evalset.py</code>):

| Set | Messages | Overall | Language | Intent | Retrieval top-1 | Correct hand-off |
|---|---|---|---|---|---|---|
| Held-out test | 25 | 96% | 100% | 100% | 100% | 67% (2 of 3) |
| Development | 60 | 98% | 100% | 100% | 98% | 100% |

The development set guided design choices. The test set was written afterwards and run once without further tuning. Its one miss: "do you provide towels for the beach" returned the beach information (with a note that towels were forwarded to the host) instead of a full hand-off.

27 automated tests cover date parsing in five languages, grounded answers, hand-off, confirmation, idempotent holds, guardrails, verification of every reply, and the cache.

## Run locally

~~~bash
git clone https://github.com/parshvigoyal/concierge-engine.git
cd concierge-engine
pip install -r requirements.txt
streamlit run app.py
~~~

Run the tests with <code>pip install pytest && pytest -q</code>.

## Project structure

~~~
app.py                      Streamlit demo: chat, live engine trace, knowledge base editor, evaluation
concierge/engine.py         orchestrator: guardrails, task graph, tools, retrieval, verification, cache
concierge/nlu.py            language detection, segmentation, intent classifier, date/guest/time extraction
concierge/retriever.py      hybrid multilingual retrieval
concierge/tools.py          calendar, pricing, early check-in, late check-out, idempotent holds
concierge/i18n.py           reply templates in five languages
concierge/property_data.py  fictional sample property and knowledge base
concierge/evalset.py        development and held-out test sets
tests/test_engine.py        automated tests
~~~

## Tech stack

Python · scikit-learn · NumPy · pandas · Streamlit
# concierge-engine
Multilingual AI guest concierge for homestays: intent parsing, RAG over property knowledge, tools with idempotent holds, guardrails and answer verification. Live Streamlit demo.
