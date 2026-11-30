"""Search modes (port of Search.swift): exact, fuzzy, regexp, mixed."""
import re
from dataclasses import dataclass, field

FUZZY_SEARCH_LIMIT = 5_000
FUZZY_THRESHOLD = 0.7


@dataclass
class SearchResult:
    item: object
    ranges: list = field(default_factory=list)  # [(start, end)] in the title
    score: float | None = None


def search(query, items, mode="exact", title=lambda i: i.title):
    if not query:
        return [SearchResult(i) for i in items]
    if mode == "regexp":
        return _regex_search(query, items, title, 0)
    if mode == "fuzzy":
        return _fuzzy_search(query, items, title)
    if mode == "mixed":
        return (
            _regex_search(re.escape(query), items, title, re.IGNORECASE)
            or _regex_search(query, items, title, 0)
            or _fuzzy_search(query, items, title)
        )
    return _regex_search(re.escape(query), items, title, re.IGNORECASE)


def _regex_search(pattern, items, title, flags):
    try:
        regex = re.compile(pattern, flags)
    except re.error:
        return []
    results = []
    for item in items:
        match = regex.search(title(item))
        if match:
            results.append(SearchResult(item, [match.span()]))
    return results


def _fuzzy_search(query, items, title):
    results = []
    for item in items:
        found = fuzzy_match(query, title(item)[:FUZZY_SEARCH_LIMIT])
        if found is not None:
            score, ranges = found
            results.append(SearchResult(item, ranges, score))
    results.sort(key=lambda r: r.score)  # stable: ties keep history order
    return results


def fuzzy_match(query, text):
    """Subsequence match scored 0 (perfect) .. 1 (worst).

    Returns (score, ranges) or None. Prefers contiguous runs and early
    matches, similar in spirit to Fuse's bitap scoring used by Maccy.
    """
    # Per-character lowering keeps indexes aligned with the original text.
    q = "".join(c.lower()[:1] or c for c in query)
    t = "".join(c.lower()[:1] or c for c in text)
    if not q or len(q) > len(t):
        return None
    best = None
    start = t.find(q[0])
    attempts = 0
    while start != -1 and attempts < 50:
        attempts += 1
        positions = _match_from(q, t, start)
        if positions is None:
            break
        gaps = sum(b - a - 1 for a, b in zip(positions, positions[1:]))
        score = min(1.0, (gaps + 0.1 * positions[0] / max(len(t), 1)) / (len(q) + gaps + 1))
        if best is None or score < best[0]:
            best = (score, positions)
            if gaps == 0:
                break
        start = t.find(q[0], start + 1)
    if best is None or best[0] > FUZZY_THRESHOLD:
        return None
    return best[0], _to_ranges(best[1])


def _match_from(q, t, start):
    positions = [start]
    pos = start
    for ch in q[1:]:
        pos = t.find(ch, pos + 1)
        if pos == -1:
            return None
        positions.append(pos)
    # tighten: pull earlier characters right to shrink gaps
    for idx in range(len(positions) - 2, -1, -1):
        pos = t.rfind(q[idx], positions[idx], positions[idx + 1])
        if pos != -1:
            positions[idx] = pos
    return positions


def _to_ranges(positions):
    ranges = []
    for p in positions:
        if ranges and ranges[-1][1] == p:
            ranges[-1] = (ranges[-1][0], p + 1)
        else:
            ranges.append((p, p + 1))
    return ranges
