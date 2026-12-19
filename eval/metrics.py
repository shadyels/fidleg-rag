"""Evaluation metrics. M1–M2 need the source-key rule and the status mapping; the rest is added in M4."""


def key_matches(ref_key: str, expected: str) -> bool:
    """Matching rule from eval/README.md: same doc and same locator, or, for report section
    numbers, a sub-section of the expected one ("ERL:4.3.1.3" matches "ERL:4.3.1").
    The "." guard keeps "4.3.10" from matching "4.3.1" and "Rz10" from matching "Rz1"."""
    return ref_key == expected or ref_key.startswith(expected + ".")


def hit_at_k(retrieved: list[str], expected: list[str]) -> bool:
    """Spec §9: at least one expected source key is among the retrieved ref_keys."""
    return any(key_matches(r, e) for r in retrieved for e in expected)


def source_recall(retrieved: list[str], expected: list[str]) -> float:
    """Spec §9a: share of the expected keys that were retrieved. Shows whether list questions
    (e.g. Q06 with 8 margin numbers) get everything they need, which hit@k cannot."""
    return sum(any(key_matches(r, e) for r in retrieved) for e in expected) / len(expected)


# eval_set.csv expected_behavior → the status the model should return (spec §9, status_correct)
EXPECTED_STATUS = {"answer": "answered", "not_covered": "not_covered",
                   "decline_advice": "out_of_scope", "clarify": "clarification_needed"}
