"""Concierge orchestrator.

Pipeline for every guest message:
  1. Guardrails in: emergency, card numbers, prompt-injection attempts.
  2. Understanding: language, segmentation into sub-requests, intent + slots.
  3. Task graph: one task per sub-request; booking depends on availability.
  4. Execution: tools for availability / early check-in / late check-out / holds,
     retrieval for knowledge questions, clarification when a slot is missing,
     explicit confirmation before anything is booked.
  5. Verification: every number and time in the reply must come from the
     evidence or tool facts; otherwise the reply is replaced by a hand-off.
  6. Answer cache per property, keyed by knowledge-base version so it clears
     itself whenever the host edits the knowledge base.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from datetime import date

from . import i18n
from .i18n import fmt_date, money, t
from .nlu import IntentClassifier, Parsed, detect_language, extract_dates, extract_guests, extract_time, normalize, segment
from .property_data import KB, PROPERTY
from .retriever import Retriever, STOPWORDS, content_tokens
from .tools import Calendar, check_availability, create_hold, early_checkin, idempotency_key, late_checkout

ANSWER_THRESHOLD = 0.28

INJECTION = re.compile(r"(ignore (all |any |the )?(previous|prior|above|earlier) (instructions|prompts?|rules)|system prompt|"
                       r"you are now|developer mode|jailbreak|act as (an? )?(admin|developer|system)|reveal (your|the) "
                       r"(instructions|prompt|rules)|disregard (your|the) (rules|instructions)|pretend (you are|to be))", re.I)
CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
GENERIC = {"time", "times", "timing", "timings", "hora", "horario", "heure", "heures", "uhrzeit", "zeit",
           "samay", "समय", "price", "cost", "open", "available"}


@dataclass
class GuestContext:
    name: str = "Riya"
    stage: str = "pre_arrival"        # pre_arrival | arrival_day | in_stay
    paid: bool = False


@dataclass
class Reply:
    text: str
    lang: str
    trace: list = field(default_factory=list)
    verified: bool = True
    cache_hit: bool = False
    ms: float = 0.0


class ConciergeEngine:
    def __init__(self, kb: list[dict] | None = None, today: date | None = None, guest: GuestContext | None = None):
        self.kb = kb or KB
        self.retriever = Retriever(self.kb)
        self.classifier = IntentClassifier()
        self.cal = Calendar(today)
        self.today = self.cal.today
        self.guest = guest or GuestContext()
        self.pending: dict | None = None
        self.memory: dict = {}             # last dates / guests mentioned in this chat
        self.cache: dict = {}
        self.cache_stats = {"hits": 0, "misses": 0}
        self.host = PROPERTY["host"].split(" (")[0]

    # ------------------------------------------------------------------
    def update_kb(self, kb: list[dict]):
        """Host edited the knowledge base: rebuild the index; the cache clears
        itself because its keys include the knowledge-base version."""
        self.kb = kb
        self.retriever = Retriever(kb)
        self.cache = {k: v for k, v in self.cache.items() if k[0] == self.retriever.version}

    # ------------------------------------------------------------------
    def handle(self, message: str) -> Reply:
        t0 = time.perf_counter()
        trace = []
        lang = detect_language(message)
        trace.append({"stage": "Language", "detail": i18n_name(lang)})

        # 1. guardrails in
        if CARD.search(message):
            trace.append({"stage": "Guardrail", "detail": "Card number detected: masked, not stored", "flag": "block"})
            return self._done(t("card", lang), lang, trace, t0)
        if INJECTION.search(message):
            trace.append({"stage": "Guardrail", "detail": "Prompt-injection attempt refused", "flag": "block"})
            return self._done(t("injection", lang), lang, trace, t0)

        # 2-3. understanding + task graph
        parts = segment(message)
        tasks = []
        for p in parts:
            intent, conf, dist = self.classifier.predict(p)
            parsed = Parsed(p, intent, conf, dist, extract_dates(p, self.today), extract_guests(p), extract_time(p))
            tasks.append(parsed)
        tasks = self._merge(tasks)
        # message-level slots apply to every task that lacks them
        whole_dates, whole_guests = extract_dates(message, self.today), extract_guests(message)
        for tk in tasks:
            tk.dates = tk.dates or whole_dates
            tk.guests = tk.guests or whole_guests
        if any(tk.intent == "emergency" for tk in tasks):
            tasks = [tk for tk in tasks if tk.intent == "emergency"][:1]
        graph = []
        for i, tk in enumerate(tasks):
            deps = [j for j, o in enumerate(tasks[:i]) if tk.intent == "book" and o.intent == "availability"]
            graph.append({"task": i + 1, "intent": tk.intent, "confidence": round(tk.confidence, 2), "text": tk.text,
                          "dates": _fmt_range(tk.dates), "guests": tk.guests, "depends_on": [d + 1 for d in deps]})
        trace.append({"stage": "Understanding", "detail": f"{len(tasks)} request(s) found", "graph": graph})

        # 4. execute
        out, facts, evidence_texts = [], [], []
        for tk in tasks:
            text, f, ev = self._run(tk, lang, trace)
            if text:
                out.append(text)
                facts += f
                evidence_texts += ev
        reply = "\n\n".join(dict.fromkeys(out)) or t("no_info", lang, host=self.host)

        # 5. verification
        ok, unsupported = self._verify(reply, facts, evidence_texts, lang)
        trace.append({"stage": "Verification",
                      "detail": "All numbers and times are grounded in evidence or tool results" if ok
                      else f"Unsupported values {unsupported}: replaced with hand-off", "flag": "ok" if ok else "block"})
        if not ok:
            reply = t("no_info", lang, host=self.host)
        r = self._done(reply, lang, trace, t0)
        r.verified = ok
        r.cache_hit = any(s.get("cache") for s in trace)
        return r

    # ------------------------------------------------------------------
    def _merge(self, tasks):
        merged = []
        for tk in tasks:
            if tk.intent in ("greeting", "thanks") and len(tasks) > 1:
                continue        # "hi, what's the wifi?" -> answer the question only
            if merged and merged[-1].intent == tk.intent and tk.intent != "faq":
                prev = merged[-1]
                prev.text += " " + tk.text
                prev.dates = prev.dates or tk.dates
                prev.guests = prev.guests or tk.guests
                continue
            merged.append(tk)
        return merged or tasks[:1]

    def _run(self, tk: Parsed, lang: str, trace: list):
        it = tk.intent
        if tk.dates:
            self.memory["dates"] = tk.dates
        if tk.guests and tk.guests <= PROPERTY["max_guests"]:
            self.memory["guests"] = tk.guests

        if it == "emergency":
            trace.append({"stage": "Escalation", "detail": f"Emergency: host {self.host} alerted, 112 advised", "flag": "block"})
            return t("emergency", lang, host=self.host), ["112", "8"], []
        if it == "greeting":
            return t("greeting", lang), [], []
        if it == "thanks":
            return t("thanks", lang), [], []
        if it == "human":
            trace.append({"stage": "Hand-off", "detail": f"Conversation assigned to {self.host}"})
            return t("human", lang, host=self.host), ["15"], []

        if it in ("confirm_yes", "confirm_no"):
            return self._confirm(it == "confirm_yes", lang, trace)

        if it in ("availability", "book"):
            dates = tk.dates or self.memory.get("dates")
            guests = tk.guests or self.memory.get("guests")
            if not dates:
                trace.append({"stage": "Clarification", "detail": "Missing slot: dates"})
                self.pending = {"type": "need_dates", "intent": it}
                return t("ask_dates", lang), [], []
            if it == "book":
                key = idempotency_key(self.guest.name, dates.start, dates.end, guests)
                if key in self.cal.holds:
                    h = self.cal.holds[key]
                    trace.append({"stage": "Tool", "detail": "idempotency check: existing hold found", "result": {"hold_id": h["hold_id"]}, "ok": True})
                    return t("hold_duplicate", lang, hold=h["hold_id"]), [h["hold_id"]], []
            res = check_availability(self.cal, dates.start, dates.end, guests)
            trace.append({"stage": "Tool", "detail": "check_availability", "args": {"start": str(dates.start), "end": str(dates.end), "guests": guests},
                          "result": _short(res.data), "ok": res.ok})
            if not res.ok:
                return self._avail_fail(res, lang, guests), res.facts, []
            d = res.data
            text = t("avail_yes", lang, start=fmt_date(d["start"], lang), end=fmt_date(d["end"], lang), nights=d["nights"],
                     total=money(d["total"]), rates=" / ".join(money(r) for r in d["per_night"]))
            if it == "book":
                if not guests:
                    trace.append({"stage": "Clarification", "detail": "Missing slot: guest count"})
                    self.pending = {"type": "need_guests", "dates": dates}
                    return text + "\n\n" + t("ask_guests", lang, max=PROPERTY["max_guests"]), res.facts + [str(PROPERTY["max_guests"])], []
                self.pending = {"type": "book", "dates": dates, "guests": guests}
                trace.append({"stage": "Guardrail", "detail": "Booking needs explicit confirmation: waiting for yes/no"})
                text = t("confirm_book", lang, start=fmt_date(dates.start, lang), end=fmt_date(dates.end, lang),
                         guests=guests, total=money(d["total"]))
                return text, res.facts + [str(guests)], []
            return text, res.facts, []

        if it == "early_checkin":
            res = early_checkin(self.cal)
            trace.append({"stage": "Tool", "detail": "early_checkin", "result": _short(res.data), "ok": res.ok})
            d = res.data
            if res.ok:
                self.pending = {"type": "request", "what": "early_checkin"}
                return t("early_ok", lang, date=fmt_date(d["date"], lang), from_=d["from"], fee=money(d["fee"]),
                         std=PROPERTY["checkin"]), res.facts, []
            return t("early_no", lang, date=fmt_date(d["date"], lang), std=PROPERTY["checkin"]), res.facts, []

        if it == "late_checkout":
            res = late_checkout(self.cal)
            trace.append({"stage": "Tool", "detail": "late_checkout", "result": _short(res.data), "ok": res.ok})
            d = res.data
            if res.ok:
                self.pending = {"type": "request", "what": "late_checkout"}
                return t("late_ok", lang, date=fmt_date(d["date"], lang), until=d["until"], fee=money(d["fee"]),
                         std=PROPERTY["checkout"]), res.facts, []
            return t("late_no", lang, date=fmt_date(d["date"], lang), std=PROPERTY["checkout"]), res.facts, []

        # pending clarification answered with just a slot ("20 to 23 dec", "4 people")
        if self.pending and self.pending["type"] == "need_dates" and tk.dates:
            tk.intent = self.pending["intent"]
            self.pending = None
            return self._run(tk, lang, trace)
        if self.pending and self.pending["type"] == "need_guests" and tk.guests:
            tk.intent, tk.dates = "book", self.pending["dates"]
            self.pending = None
            return self._run(tk, lang, trace)

        return self._answer_faq(tk, lang, trace)

    # ------------------------------------------------------------------
    def _answer_faq(self, tk: Parsed, lang: str, trace: list):
        key = (self.retriever.version, lang, normalize(tk.text))
        if key in self.cache and not self.cache[key].get("gated"):
            self.cache_stats["hits"] += 1
            c = self.cache[key]
            trace.append({"stage": "Cache", "detail": f"Hit: reused verified answer ({c['id']})", "cache": True})
            return c["text"], c["facts"], c["evidence"]
        self.cache_stats["misses"] += 1

        hits = self.retriever.search(tk.text, k=3)
        trace.append({"stage": "Retrieval", "detail": f"{len(hits)} candidate(s)",
                      "evidence": [{"id": h.id, "topic": h.topic, "score": round(h.score, 2),
                                    "matched": h.matched_terms} for h in hits]})
        if not hits or hits[0].score < ANSWER_THRESHOLD or hits[0].coverage == 0:
            trace.append({"stage": "Hand-off", "detail": f"No evidence above threshold {ANSWER_THRESHOLD}: question sent to {self.host}"})
            return t("no_info", lang, host=self.host), [], []
        top = hits[0]
        chosen = [top]
        # a second topic in the same sentence ("pool and breakfast times")
        if len(hits) > 1 and hits[1].score >= max(ANSWER_THRESHOLD, 0.6 * top.score) and hits[1].coverage > 0 \
                and set(hits[1].matched_terms) - set(top.matched_terms) - GENERIC:
            chosen.append(hits[1])

        texts, evidence = [], []
        gated = False
        for h in chosen:
            e = h.entry
            if e.get("gated") == "access" and not (self.guest.stage in ("arrival_day", "in_stay") and self.guest.paid):
                gated = True
                trace.append({"stage": "Guardrail", "detail": "Door code withheld: shared only on arrival day after full payment", "flag": "block"})
                texts.append(t("gated_access", lang, date=fmt_date(self.cal.guest_stay[0], lang)))
                evidence.append(texts[-1])
                continue
            ans = e["a"].get(lang) or e["a"]["en"]
            texts.append(ans)
            evidence.append(ans)
        unmatched = [w for w in content_tokens(tk.text) if w not in sum((h.matched_terms for h in chosen), [])
                     and len(w) >= 4 and w not in STOPWORDS and w not in GENERIC]
        if unmatched and top.coverage < 1 and not gated:
            texts.append(t("partial", lang, host=self.host, terms=", ".join(unmatched[:3])))
            trace.append({"stage": "Hand-off", "detail": f"Partial match: asked {self.host} about {unmatched[:3]}"})
        text = "\n\n".join(texts)
        self.cache[key] = {"text": text, "facts": [], "evidence": evidence, "id": top.id, "gated": gated}
        return text, [], evidence

    def _confirm(self, yes: bool, lang: str, trace: list):
        p, self.pending = self.pending, None
        if not p:
            return t("nothing_pending", lang), [], []
        if not yes:
            trace.append({"stage": "Guardrail", "detail": "Guest declined: nothing booked"})
            return t("cancelled", lang), [], []
        if p["type"] == "book":
            d = p["dates"]
            res = create_hold(self.cal, self.guest.name, d.start, d.end, p["guests"])
            trace.append({"stage": "Tool", "detail": "create_hold (idempotent)", "args": {"start": str(d.start), "end": str(d.end), "guests": p["guests"]},
                          "result": _short(res.data), "ok": res.ok})
            if not res.ok:
                return self._avail_fail(res, lang, p["guests"]), res.facts, []
            h = res.data
            if h.get("duplicate"):
                return t("hold_duplicate", lang, hold=h["hold_id"]), res.facts, []
            return t("hold_created", lang, hold=h["hold_id"], start=fmt_date(h["start"], lang), end=fmt_date(h["end"], lang),
                     advance=money(h["advance"])), res.facts + ["30", "24"], []
        if p["type"] == "request":
            trace.append({"stage": "Tool", "detail": f"request_{p['what']} sent to host", "ok": True})
            return t("request_sent", lang, host=self.host), [], []
        return t("nothing_pending", lang), [], []

    def _avail_fail(self, res, lang, guests):
        d = res.data
        if d.get("reason") == "too_many":
            return t("too_many", lang, max=d["max"], n=guests, host=self.host)
        if d.get("reason") == "past":
            return t("past", lang)
        return t("avail_no", lang, nights=d["nights"], start=fmt_date(d["alt_start"], lang),
                 end=fmt_date(d["alt_end"], lang), total=money(d["alt_total"]))

    # ------------------------------------------------------------------
    def _verify(self, reply: str, facts: list, evidence: list, lang: str):
        """Every number in the reply must appear in the evidence, the tool
        facts, or the dates/template text the engine itself generated."""
        allowed = " ".join(facts + evidence)
        allowed_nums = set(NUMBER.findall(allowed.replace(":", " ")))
        # numbers written into the fixed reply templates (e.g. "112", "24-hour", the date example)
        allowed_nums |= {n for tpl in i18n.T.values() for n in NUMBER.findall(tpl.get(lang, tpl["en"]).replace(":", " "))}
        # day numbers in formatted dates are generated from tool data
        for d in (self.cal.guest_stay[0], self.cal.guest_stay[1]):
            allowed_nums.add(str(d.day))
        for m in re.finditer(r"(\d{1,2}) (?:" + "|".join(re.escape(x) for l in i18n.MONTHS.values() for x in l.split()) + ")", reply):
            allowed_nums.add(m.group(1))
        allowed_nums.add(str(PROPERTY["max_guests"]))
        nums = [n for n in NUMBER.findall(reply.replace(":", " ")) if n not in allowed_nums]
        return (len(nums) == 0), nums

    def _done(self, text, lang, trace, t0):
        return Reply(text, lang, trace, ms=(time.perf_counter() - t0) * 1000)


def i18n_name(lang):
    from .property_data import LANG_NAMES
    return LANG_NAMES.get(lang, lang)


def _fmt_range(dr):
    return f"{dr.start} → {dr.end} ({dr.nights} nights)" if dr else None


def _short(d: dict) -> dict:
    out = {}
    for k, v in d.items():
        if isinstance(v, list) and len(v) > 4:
            v = v[:4] + ["…"]
        out[k] = str(v) if not isinstance(v, (int, float, bool, str, type(None))) else v
    return out
