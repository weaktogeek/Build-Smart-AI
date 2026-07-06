"""Document summarization skill, reusable across BuildSmart AI agents.

Deliberately deterministic (no LLM call): a fast, free, testable way to
compress a long report before it is placed into an agent's prompt.
"""

from __future__ import annotations

import re

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_WORD_RE = re.compile(r"[A-Za-z]{3,}")

_STOPWORDS = frozenset(
    """
    the and for are was were with that this from has have had will would
    could should there their they them his her its our your not but you
    all any been being into over under while than then also more most
    each such only very just about into onto out off same
    """.split()
)


def summarize_document(text: str, max_sentences: int = 5) -> str:
    """Produce a short extractive summary of a construction report.

    Scores each sentence by the frequency of its non-stopword terms
    within the document, then returns the top-scoring sentences in their
    original order.

    Args:
        text: The full report text to summarize.
        max_sentences: Maximum number of sentences to include.

    Returns:
        The extractive summary, or the original text unchanged if it
        already has at most ``max_sentences`` sentences.
    """
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text.strip()) if s.strip()]
    if len(sentences) <= max_sentences:
        return " ".join(sentences)

    word_frequency: dict[str, int] = {}
    for word in _WORD_RE.findall(text.lower()):
        if word in _STOPWORDS:
            continue
        word_frequency[word] = word_frequency.get(word, 0) + 1

    def score(sentence: str) -> int:
        words = _WORD_RE.findall(sentence.lower())
        return sum(word_frequency.get(w, 0) for w in words)

    ranked_indices = sorted(range(len(sentences)), key=lambda i: score(sentences[i]), reverse=True)
    top_indices = sorted(ranked_indices[:max_sentences])
    return " ".join(sentences[i] for i in top_indices)
