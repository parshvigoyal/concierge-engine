"""Evidence retrieval over the property knowledge base.

Scoring is a hybrid of two signals computed on content words only (stop words
in all five languages are removed first):

* keyword coverage: the share of the query's content words found in the entry's
  vocabulary (its questions in every language, keywords and topic), with prefix
  matching so "parken" finds "parking" and "réserver" finds "réserve";
* character n-gram TF-IDF similarity, robust to typos and mixed scripts.

An entry's score is 0.55 * coverage + 0.45 * best character similarity.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from .nlu import normalize
from .property_data import LANGS

STOPWORDS = set("""
a an the is are was be do does did can could would should will may might i me my we us our you your it its this that
there here what whats what's which who when where how why to of in on at for from by with and or but if any some please
hi hello hey have has had get got tell know want need much many about also just there's is there are there ok bring near
villa house property place far distance till until long take takes
el la los las un una unos unas es son está están de del al y o que qué cuál cuáles cuándo dónde cómo hay por para con
mi tu su nos se me te lo le podemos puedo puede quiero tiene tienen
le la les un une des est sont de du au aux et ou que quel quelle quels quelles quand où comment y a il pour par avec
mon ma mes votre vos nous vous je on peut peut-on est-ce qu'il ce cette ici près puis-je a-t-il y-a-t-il il loin lejos
der die das ein eine einen ist sind gibt es wie wann wo was welche und oder für von mit zu zum zur am im ich wir sie
mein meine ihr ihre können kann darf bitte uns man einen weit
kya hai hain ka ki ke ko se mein me main hum mujhe aap tum kab kaise kahan koi bhi tak toh ho hota hoti sakte sakta
क्या है हैं का की के को से में मैं हम मुझे आप कब कैसे कहाँ कोई भी तक तो हो सकते सकता
""".split())


def content_tokens(text: str) -> list[str]:
    toks = re.findall(r"[\wऀ-ॿ'-]+", normalize(text))
    out = []
    for t in toks:
        t = t.strip("'-")
        if len(t) < 2 or t in STOPWORDS or t.isdigit():
            continue
        out.append(t)
    return out


def _common_prefix(a: str, b: str) -> int:
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def _match(tok: str, vocab: set[str]) -> bool:
    """Exact match, or a shared prefix covering most of both words
    (parken ~ parking, réserver ~ réserve), but not life ~ lifeguard."""
    if tok in vocab:
        return True
    if len(tok) < 4:
        return False
    for v in vocab:
        if len(v) < 4 or abs(len(v) - len(tok)) > 3:
            continue
        if _common_prefix(tok, v) >= max(4, int(0.6 * min(len(tok), len(v)) + 0.5)):
            return True
    return False


@dataclass
class Evidence:
    id: str
    topic: str
    score: float
    coverage: float
    char_sim: float
    matched_terms: list
    entry: dict


class Retriever:
    def __init__(self, kb: list[dict], w_cov: float = 0.55):
        self.kb = kb
        self.version = hashlib.md5(json.dumps(kb, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]
        self.w_cov = w_cov
        self.vocab = []
        docs, owners = [], []
        for i, e in enumerate(kb):
            texts = [e["q"][l] for l in LANGS if e["q"].get(l)] + e.get("alt", []) + [e.get("keys", ""), e.get("topic", "")]
            vocab = set()
            for tx in texts:
                vocab.update(content_tokens(tx))
                docs.append(" ".join(content_tokens(tx)))
                owners.append(i)
            self.vocab.append(vocab)
        self.owners = np.array(owners)
        self.vc = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self.Mc = self.vc.fit_transform(docs)
        # Raw phrasings (stop words kept) for queries made only of common words,
        # such as "how do I get there".
        raw, raw_owner = [], []
        for i, e in enumerate(kb):
            for tx in [e["q"][l] for l in LANGS if e["q"].get(l)] + e.get("alt", []):
                raw.append(normalize(tx)); raw_owner.append(i)
        self.raw_owner = np.array(raw_owner)
        self.vr = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True)
        self.Mr = self.vr.fit_transform(raw)

    def search(self, query: str, k: int = 3) -> list[Evidence]:
        qt = content_tokens(query)
        if not qt:
            sims = (self.Mr @ self.vr.transform([normalize(query)]).T).toarray().ravel()
            if not len(sims):
                return []
            i = int(self.raw_owner[int(np.argmax(sims))])
            s = float(sims.max())
            e = self.kb[i]
            return [Evidence(e["id"], e["topic"], s, 1.0 if s >= 0.75 else 0.0, s, [], e)] if s >= 0.75 else []
        sims = (self.Mc @ self.vc.transform([" ".join(qt)]).T).toarray().ravel()
        best_char = np.zeros(len(self.kb))
        np.maximum.at(best_char, self.owners, sims)
        results = []
        for i, e in enumerate(self.kb):
            hits = [t for t in qt if _match(t, self.vocab[i])]
            cov = len(hits) / len(qt)
            score = self.w_cov * cov + (1 - self.w_cov) * float(best_char[i])
            results.append(Evidence(e["id"], e["topic"], score, cov, float(best_char[i]), hits, e))
        results.sort(key=lambda ev: -ev.score)
        return results[:k]
