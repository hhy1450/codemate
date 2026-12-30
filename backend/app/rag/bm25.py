"""零依赖 BM25 实现（Okapi BM25）。"""
from __future__ import annotations

import math
import re

_TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+|[\u4e00-\u9fff]+")


def tokenize(text: str) -> list[str]:
    """标识符友好分词：camelCase/snake_case 拆开 + 连续中文按词块保留。"""
    words: list[str] = []
    for t in _TOKEN.findall(text):
        if t[0].isascii():
            # 先按 snake_case 的下划线拆，再对每段做 camelCase 拆
            for seg in re.split(r"_+", t):
                if not seg:
                    continue
                parts = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z0-9]+", seg)
                words += [p.lower() for p in parts if p]
        else:
            words.append(t)
            # 中文再切 2-gram 提升召回
            if len(t) >= 3:
                words += [t[i:i + 2] for i in range(len(t) - 1)]
    return [w for w in words if w]


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = docs
        self.doc_len = [len(d) for d in docs]
        self.avg_len = (sum(self.doc_len) / len(docs)) if docs else 0.0
        self.df: dict[str, int] = {}
        self.tf: list[dict[str, int]] = []
        for d in docs:
            freq: dict[str, int] = {}
            for w in d:
                freq[w] = freq.get(w, 0) + 1
            self.tf.append(freq)
            for w in freq:
                self.df[w] = self.df.get(w, 0) + 1
        self.n = len(docs)

    def score(self, query_tokens: list[str], idx: int) -> float:
        s = 0.0
        dl = self.doc_len[idx] or 1
        for q in query_tokens:
            f = self.tf[idx].get(q, 0)
            if not f:
                continue
            df = self.df.get(q, 0)
            idf = math.log(1 + (self.n - df + 0.5) / (df + 0.5))
            s += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / (self.avg_len or 1)))
        return s

    def search(self, query: str, top_k: int = 3) -> list[tuple[int, float]]:
        if not self.docs:
            return []
        toks = tokenize(query)
        ranked = sorted(((self.score(toks, i), i) for i in range(self.n)),
                        key=lambda x: -x[0])
        return [(i, sc) for sc, i in ranked[:top_k] if sc > 0]
