"""Deduplication and normalization for extracted lab test items."""
from src.shared.types import TestItem
from src.extractor.ner_engine import LAB_ALIAS_MAP


def normalize(name: str) -> str:
    """
    Normalize a lab test name: unify case, remove spaces, expand aliases.
    """
    if not name:
        return ""

    # Strip whitespace and normalize case
    cleaned = name.strip()
    upper = cleaned.upper()

    # Check alias map first (exact key match)
    if upper in LAB_ALIAS_MAP:
        return LAB_ALIAS_MAP[upper]

    # Check if it's a known canonical name itself
    for abbrev, canonical in LAB_ALIAS_MAP.items():
        if upper == abbrev.upper():
            return canonical

    # Return upper-cased original (unknown terms pass through)
    return upper


def _edit_distance(s1: str, s2: str) -> int:
    """Compute Levenshtein edit distance between two strings."""
    if len(s1) < len(s2):
        return _edit_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)

    prev = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1):
        curr = [i + 1]
        for j, c2 in enumerate(s2):
            curr.append(
                min(prev[j + 1] + 1, curr[j] + 1, prev[j] + (c1 != c2))
            )
        prev = curr
    return prev[-1]


def _similarity(s1: str, s2: str) -> float:
    """
    Compute similarity score [0, 1] based on edit distance.
    1.0 = identical, 0.0 = completely different.
    """
    if s1 == s2:
        return 1.0
    max_len = max(len(s1), len(s2))
    if max_len == 0:
        return 1.0
    return 1.0 - _edit_distance(s1, s2) / max_len


def deduplicate_items(items: list[TestItem], threshold: float = 0.85) -> list[TestItem]:
    """
    Deduplicate a list of TestItems by normalized name.

    Uses two-stage deduplication:
    1. Exact canonical match (normalized name same)
    2. Fuzzy match (edit distance similarity >= threshold)

    When duplicates are found, retains the item with the highest ner_confidence.
    If confidences are equal, keeps the first occurrence.
    """
    if not items:
        return []

    # Build normalized -> best item mapping
    # Stage 1: group by exact canonical match
    canonical_map: dict[str, TestItem] = {}
    canonical_seen: dict[str, int] = {}  # track first occurrence order

    for item in items:
        key = item.normalized_name
        if key not in canonical_map:
            canonical_map[key] = item
            canonical_seen[key] = len(canonical_seen)
        else:
            # Keep higher confidence item
            existing = canonical_map[key]
            if item.ner_confidence > existing.ner_confidence:
                canonical_map[key] = item

    # Stage 2: fuzzy merge for near-duplicate names not caught above
    keys = list(canonical_map.keys())
    merged_keys: set[str] = set()

    for i, key_i in enumerate(keys):
        if key_i in merged_keys:
            continue

        merged_keys.add(key_i)
        best_item = canonical_map[key_i]
        best_idx = canonical_seen[key_i]

        for key_j in keys[i + 1 :]:
            if key_j in merged_keys:
                continue

            sim = _similarity(key_i, key_j)
            if sim >= threshold:
                merged_keys.add(key_j)
                candidate = canonical_map[key_j]
                # Keep higher confidence, or earlier if equal
                if candidate.ner_confidence > best_item.ner_confidence:
                    best_item = candidate
                    best_idx = canonical_seen[key_j]
                elif (
                    candidate.ner_confidence == best_item.ner_confidence
                    and canonical_seen[key_j] < best_idx
                ):
                    best_item = candidate
                    best_idx = canonical_seen[key_j]

        canonical_map[key_i] = best_item

    # Return deduplicated list preserving insertion order (first occurrence wins)
    result: list[TestItem] = []
    seen: set[str] = set()
    for item in items:
        if item.normalized_name not in seen:
            seen.add(item.normalized_name)
            result.append(canonical_map[item.normalized_name])

    return result


def dedupe_and_normalize(raw_items: list[TestItem]) -> list[TestItem]:
    """
    Convenience API: normalize names then deduplicate.
    """
    normalized = [
        TestItem(
            name=item.name,
            normalized_name=normalize(item.name),
            ner_confidence=item.ner_confidence,
            source_text=item.source_text,
            aliases=item.aliases,
        )
        for item in raw_items
    ]
    return deduplicate_items(normalized)