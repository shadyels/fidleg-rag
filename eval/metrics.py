"""Evaluation metrics. M1 needs only the source-key matching rule; the rest is added in M4."""


def key_matches(ref_key: str, expected: str) -> bool:
    """Matching rule from eval/README.md: same doc and same locator, or, for report section
    numbers, a sub-section of the expected one ("ERL:4.3.1.3" matches "ERL:4.3.1").
    The "." guard keeps "4.3.10" from matching "4.3.1" and "Rz10" from matching "Rz1"."""
    return ref_key == expected or ref_key.startswith(expected + ".")
