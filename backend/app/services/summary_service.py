"""Free, offline extractive reduction for dense clinical prose.

Ranks sentences by clinical-term frequency and keeps the top few before
translation. Every returned sentence is verbatim from the source — this is a
sentence picker, not a rewriter, so no new clinical statements can appear.
"""

from __future__ import annotations

import re

MIN_SENTENCES = 4
MAX_SENTENCES = 6
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
# Word-frequency extractive ranking (Luhn-style); no models, no NLTK downloads.
STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "at",
    "by", "is", "are", "be", "as", "this", "that", "from", "it", "will", "should",
}


def _rank(text: str, max_sentences: int) -> list[str]:
    sentences = [s.strip() for s in SENTENCE_SPLIT.split(re.sub(r"\s+", " ", text)) if s.strip()]
    if len(sentences) <= MIN_SENTENCES:
        return sentences
    words = [w.lower() for w in re.findall(r"[A-Za-z]+", text) if w.lower() not in STOPWORDS]
    freq: dict[str, int] = {}
    for word in words:
        freq[word] = freq.get(word, 0) + 1
    scored = []
    for index, sentence in enumerate(sentences):
        tokens = [w.lower() for w in re.findall(r"[A-Za-z]+", sentence)]
        score = sum(freq.get(t, 0) for t in tokens) / (len(tokens) ** 0.5 or 1)
        scored.append((score, index, sentence))
    top = sorted(scored, key=lambda x: x[0], reverse=True)[:max_sentences]
    return [sentence for _, _, sentence in sorted(top, key=lambda x: x[1])]


def condense(text: str, max_sentences: int = MAX_SENTENCES) -> list[str]:
    """Extractive reduction: every returned sentence is verbatim from the input."""
    return _rank(text, max_sentences)
