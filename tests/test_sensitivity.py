from eval.metrics import hit_at_k, source_recall
from eval.sensitivity import passes_rule

P = {"min_hit_gain_questions": 2, "min_source_recall_gain": 0.05}


def test_hit_and_recall_use_the_section_prefix_rule():
    retrieved = ["RS:Rz10", "ERL:4.3.1.3"]
    assert hit_at_k(retrieved, ["RS:Rz1", "ERL:4.3.1"])            # 4.3.1.3 is inside 4.3.1
    assert not hit_at_k(retrieved, ["RS:Rz1"])                      # Rz10 is not Rz1
    assert source_recall(retrieved, ["RS:Rz9", "RS:Rz10", "RS:Rz11", "ERL:4.3.1"]) == 0.5


def _row(hits: dict, recall: float) -> dict:
    return {"hits": hits, "source_recall": recall}


def test_rule_needs_two_more_hits_or_005_recall():
    default = _row({"Q1": False, "Q2": False, "Q20": True}, 0.50)
    assert passes_rule(_row({"Q1": True, "Q2": True, "Q20": True}, 0.50), default, {"Q20"}, P)
    assert not passes_rule(_row({"Q1": True, "Q2": False, "Q20": True}, 0.54), default, {"Q20"}, P)
    assert passes_rule(_row({"Q1": False, "Q2": False, "Q20": True}, 0.55), default, {"Q20"}, P)


def test_rule_rejects_a_new_miss_on_a_version_trap():
    default = _row({"Q1": False, "Q2": False, "Q20": True}, 0.50)
    assert not passes_rule(_row({"Q1": True, "Q2": True, "Q20": False}, 0.70), default, {"Q20"}, P)
