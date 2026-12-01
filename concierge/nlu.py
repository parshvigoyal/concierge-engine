"""Language detection, message segmentation, intent classification and slot extraction."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from .property_data import INTENT_EXAMPLES

# ---------------------------------------------------------------------------
# Language detection (script + stop-word scoring, works on short chat messages)
# ---------------------------------------------------------------------------

_STOP = {
    "en": "the is are what when where how can could we i you my your a an to for of and do does please is there any".split(),
    "es": "el la los las es qué que cuál cuándo dónde cómo hay por para de y podemos puedo una un mi tu está gracias hola quiero del al noches enero febrero diciembre".split(),
    "fr": "le la les est quel quelle quels quand où comment y a-t-il pour de et nous je vous une un mon votre peut-on merci bonjour veux du au des avec possible plus tôt tard janvier février avril juillet août décembre".split(),
    "de": "der die das ist wie wann wo was gibt es für und wir ich sie ein eine mein ihr können darf danke hallo möchte vom bis zum am nacht nächte gäste früher später januar februar märz dezember kann man einen weit".split(),
    "hi_latn": "kya hai hain kab kaise kahan mujhe hum ko ka ki ke se tak mein nahi haan karna milega sakte sakta chahiye aur".split(),
}


def detect_language(text: str) -> str:
    """Return one of en, hi, es, fr, de."""
    if re.search(r"[ऀ-ॿ]", text):
        return "hi"
    t = text.lower()
    scores = {k: 0.0 for k in _STOP}
    for tok in re.findall(r"[a-zà-öø-ÿß'-]+", t):
        for lang, words in _STOP.items():
            if tok in words:
                scores[lang] += 1
    if re.search(r"[ñ¿¡]", t):
        scores["es"] += 2
    if re.search(r"[äöüß]", t):
        scores["de"] += 2
    if re.search(r"[èêàçù]|\b(l'|d'|qu')", t):
        scores["fr"] += 2
    best = max(scores, key=scores.get)
    if scores[best] == 0:
        return "en"
    if best == "hi_latn":
        return "hi"
    # English wins ties: it is the most common language for short messages
    if scores["en"] >= scores[best]:
        return "en"
    return best


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower().strip()
    return re.sub(r"\s+", " ", text)


# ---------------------------------------------------------------------------
# Segmentation: one message can hold several requests
# ---------------------------------------------------------------------------

_QSTART = r"(?:what|what's|whats|where|when|how|can|could|is|are|do|does|please|also|qué|cuál|dónde|puedo|podemos|quel|quelle|où|peut|est-ce|wie|wann|wo|was|gibt|können|kya|क्या)"
_CONNECTORS = [
    rf"\s+and\s+(?={_QSTART}\b)", rf"\s+(?:and also|also|plus)\s+", r"\s+(?:aur|और)\s+",
    rf"\s+y\s+(?={_QSTART}\b)", rf"\s+et\s+(?={_QSTART}\b)", rf"\s+und\s+(?={_QSTART}\b)",
]


def segment(text: str) -> list[str]:
    parts = re.split(r"(?<=[?!।])\s+|(?<=\.)\s+(?=[A-ZÀ-Öऀ-ॿ¿])|\n+", text.strip())
    out = []
    for p in parts:
        pieces = [p]
        for pat in _CONNECTORS:
            nxt = []
            for piece in pieces:
                nxt.extend(re.split(pat, piece, flags=re.IGNORECASE))
            pieces = nxt
        out.extend(s.strip(" ,;") for s in pieces if len(s.strip(" ,;")) >= 2)
    return out or [text.strip()]


# ---------------------------------------------------------------------------
# Intent classifier
# ---------------------------------------------------------------------------

class IntentClassifier:
    """Char + word TF-IDF features with logistic regression, trained on
    multilingual example messages. Rule overrides cover yes/no replies."""

    YES = r"^(yes|yeah|yep|sure|ok|okay|confirm|go ahead|do it|haan|ha|हाँ|हां|ठीक है|sí|si|claro|oui|d'accord|ja|genau|klar)\b"
    NO = r"^(no|nope|cancel|don't|do not|nahi|नहीं|non|nein|mejor no)\b"

    def __init__(self):
        X, y = [], []
        for intent, examples in INTENT_EXAMPLES.items():
            for e in examples:
                X.append(normalize(e))
                y.append(intent)
        feats = FeatureUnion([
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=1)),
            ("word", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True,
                                     token_pattern=r"(?u)[\wऀ-ॿ'-]+")),
        ])
        self.model = Pipeline([("f", feats), ("clf", LogisticRegression(C=12, max_iter=3000, class_weight="balanced"))])
        self.model.fit(X, y)
        self.labels = list(self.model.classes_)

    def predict(self, text: str) -> tuple[str, float, dict]:
        t = normalize(text)
        if re.search(self.YES, t) and len(t.split()) <= 4:
            return "confirm_yes", 1.0, {"confirm_yes": 1.0}
        if re.search(self.NO, t) and len(t.split()) <= 4:
            return "confirm_no", 1.0, {"confirm_no": 1.0}
        probs = self.model.predict_proba([t])[0]
        dist = {l: float(p) for l, p in zip(self.labels, probs)}
        best = max(dist, key=dist.get)
        # keyword rules for strong cues the classifier may blur
        cancel = re.search(r"cancel|रद्द|cancelar|annul|stornier|refund|reembolso|rembours|erstatt", t)
        if re.search(r"\b(book|reserve|reserv|réserv|buchen|बुक|booking)\w*", t) and best in ("availability", "faq") and not cancel:
            best = "book"
        if best == "book" and cancel:
            best = "faq"
        # early / late check-in need an early / late cue; otherwise it's a question
        if best == "early_checkin" and not re.search(r"early|earlier|before|jaldi|जल्दी|पहले|antes|temprano|tôt|avant|anticip|früh|vor\b|\d", t):
            best = "faq"
        if best == "late_checkout" and not re.search(r"late|later|after|der\b|देर|बाद|tarde|tard|später|nach\b|\d", t):
            best = "faq"
        # a greeting word inside a real question ("good places to eat") is a question
        if best in ("greeting", "thanks") and len(re.findall(r"\w+", t)) > 3:
            best = "faq"
        if re.search(r"\b(available|availability|free|libre|libres|khali|खाली|disponible|frei|price|rate|cost|cuánto|prix|kostet|kiraya|किराया)\b", t) \
                and best == "faq" and (extract_dates(t) or re.search(r"night|noche|nuit|nacht|रात|raat", t)):
            best = "availability"
        if re.search(r"(emergenc|ambulance|fire\b|doctor|hospital|injur|bleed|आग|डॉक्टर|अस्पताल|urgencia|médico|urgence|notfall|arzt|krankenhaus)", t):
            best = "emergency"
        return best, dist.get(best, 1.0), dist


# ---------------------------------------------------------------------------
# Slot extraction: dates, guest count, time
# ---------------------------------------------------------------------------

MONTHS = {
    1: "jan january janvier januar enero ene जनवरी", 2: "feb february février fevrier februar febrero फ़रवरी फरवरी",
    3: "mar march mars märz marzo मार्च", 4: "apr april avril abril अप्रैल", 5: "may mai mayo मई",
    6: "jun june juin juni junio जून", 7: "jul july juillet juli julio जुलाई",
    8: "aug august août aout agosto अगस्त", 9: "sep sept september septembre septiembre सितंबर",
    10: "oct october octobre oktober octubre अक्टूबर", 11: "nov november novembre noviembre नवंबर",
    12: "dec december décembre decembre dezember diciembre dic दिसंबर",
}
_MONTH_LOOKUP = {w: m for m, ws in MONTHS.items() for w in ws.split()}
_MONTH_RE = "(" + "|".join(sorted(map(re.escape, _MONTH_LOOKUP), key=len, reverse=True)) + r")\.?"
_RANGE_SEP = r"\s*(?:-|–|—|to|till|until|through|se|से|tak|al|hasta|au|jusqu'au|bis|and)\s*"
_D = r"(\d{1,2})(?:st|nd|rd|th|er|\.)?"


@dataclass
class DateRange:
    start: date
    end: date            # check-out day (exclusive)

    @property
    def nights(self) -> int:
        return (self.end - self.start).days


def _mk(day, month, today, year=None):
    y = year or today.year
    try:
        d = date(y, month, day)
    except ValueError:
        return None
    if year is None and d < today - timedelta(days=1):
        try:
            d = date(y + 1, month, day)
        except ValueError:
            return None
    return d


def _fix_end(start, end):
    if end <= start:
        try:
            end = date(end.year + (1 if end.month == 12 else 0), (end.month % 12) + 1, end.day) \
                if end.day > start.day or end.month != start.month else date(end.year + 1, end.month, end.day)
        except ValueError:
            return None
    return end if end > start else None


def extract_dates(text: str, today: date | None = None) -> DateRange | None:
    """Find a stay date range in free text (5 languages). Returns None if no date."""
    today = today or date.today()
    t = normalize(text)
    m_ = lambda s: _MONTH_LOOKUP[s.rstrip(".")]

    nights = None
    mn = re.search(r"(\d{1,2})\s*(?:nights?|noches?|nuits?|nächte|nacht|रात|raat)", t)
    if mn:
        nights = int(mn.group(1))

    # 20 to 23 december / 20-23 dic / 20 se 23 दिसंबर
    m = re.search(_D + _RANGE_SEP + _D + r"\s*(?:de\s+|of\s+)?" + _MONTH_RE, t)
    if m:
        s = _mk(int(m.group(1)), m_(m.group(3)), today)
        e = s and _mk(int(m.group(2)), m_(m.group(3)), s)
        e = e and _fix_end(s, e)
        if s and e:
            return DateRange(s, e)
    # 28 december to 2 january
    m = re.search(_D + r"\s*(?:de\s+|of\s+)?" + _MONTH_RE + _RANGE_SEP + _D + r"\s*(?:de\s+|of\s+)?" + _MONTH_RE, t)
    if m:
        s = _mk(int(m.group(1)), m_(m.group(2)), today)
        e = s and _mk(int(m.group(3)), m_(m.group(4)), s)
        if s and e and e > s:
            return DateRange(s, e)
    # december 20 to 23 / dec 20 - jan 2
    m = re.search(_MONTH_RE + r"\s*" + _D + _RANGE_SEP + r"(?:" + _MONTH_RE + r"\s*)?" + _D, t)
    if m:
        s = _mk(int(m.group(2)), m_(m.group(1)), today)
        em = m_(m.group(3)) if m.group(3) else m_(m.group(1))
        e = s and _mk(int(m.group(4)), em, s)
        e = e and _fix_end(s, e)
        if s and e:
            return DateRange(s, e)
    # 20/12 - 23/12
    m = re.search(r"(\d{1,2})[/.](\d{1,2})(?:[/.](\d{2,4}))?" + _RANGE_SEP + r"(\d{1,2})[/.](\d{1,2})(?:[/.](\d{2,4}))?", t)
    if m:
        y1 = int(m.group(3)) if m.group(3) else None
        y1 = y1 + 2000 if y1 and y1 < 100 else y1
        s = _mk(int(m.group(1)), int(m.group(2)), today, y1)
        e = s and _mk(int(m.group(4)), int(m.group(5)), s)
        if s and e and e > s:
            return DateRange(s, e)

    start = None
    # single date: 20 december / december 20 / 20/12
    m = re.search(_D + r"\s*(?:de\s+|of\s+)?" + _MONTH_RE, t) or None
    if m:
        start = _mk(int(m.group(1)), m_(m.group(2)), today)
    else:
        m = re.search(_MONTH_RE + r"\s*" + _D, t)
        if m:
            start = _mk(int(m.group(2)), m_(m.group(1)), today)
        else:
            m = re.search(r"\b(\d{1,2})[/.](\d{1,2})\b", t)
            if m and int(m.group(2)) <= 12:
                start = _mk(int(m.group(1)), int(m.group(2)), today)
    if start is None:
        if re.search(r"day after tomorrow|parso|परसों|pasado mañana|après-demain|übermorgen", t):
            start = today + timedelta(days=2)
        elif re.search(r"tomorrow|kal\b|कल|mañana|demain|morgen", t):
            start = today + timedelta(days=1)
        elif re.search(r"today|tonight|aaj|आज|hoy|esta noche|aujourd'hui|ce soir|heute", t):
            start = today
        elif re.search(r"(next|this|coming)\s+weekend|weekend|fin de semana|week-end|wochenende|वीकेंड", t):
            ahead = (4 - today.weekday()) % 7
            if re.search(r"next\s+weekend|próximo fin|prochain week|nächstes wochenende", t) and ahead < 3:
                ahead += 7
            start = today + timedelta(days=ahead)
            return DateRange(start, start + timedelta(days=nights or 2))
    if start is None:
        return None
    return DateRange(start, start + timedelta(days=nights or 1))


def extract_guests(text: str) -> int | None:
    t = normalize(text)
    m = re.search(r"(\d{1,2})\s*(?:people|persons?|guests?|adults?|pax|of us|log|लोग|मेहमान|personas|huéspedes|adultos|personnes|adultes|personen|gäste|erwachsene)", t)
    if not m:
        m = re.search(r"(?:we are|we're|for|party of|somos|nous sommes|wir sind|hum)\s+(\d{1,2})\b(?!\s*(?:nights?|noches?|nuits?|nächte|am|pm|:|/|st|nd|rd|th))", t)
    return int(m.group(1)) if m else None


def extract_time(text: str) -> str | None:
    t = normalize(text)
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)", t)
    if m:
        h = int(m.group(1)) % 12 + (12 if m.group(3).startswith("p") else 0)
        return f"{h:02d}:{m.group(2) or '00'}"
    m = re.search(r"\b(\d{1,2})(?::|h)(\d{2})\b", t) or re.search(r"\b(\d{1,2})\s*(?:uhr|baje|बजे|h)\b", t)
    if m:
        mins = m.group(2) if m.lastindex and m.lastindex >= 2 else "00"
        return f"{int(m.group(1)):02d}:{mins}"
    return None


@dataclass
class Parsed:
    text: str
    intent: str
    confidence: float
    dist: dict = field(default_factory=dict)
    dates: DateRange | None = None
    guests: int | None = None
    time: str | None = None
