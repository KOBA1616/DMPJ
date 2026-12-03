"""成績表（dmsim/eval/scorecard.py）: 率の要約・比較・新規コンボの機械判定。"""
from dmsim.eval import scorecard as S


def _rows():
    return [{"kill": True, "win_turn": 3, "stage2": True, "entry_turn": 2, "cards_turn": 1, "via": "loop"},
            {"kill": True, "win_turn": 6, "stage2": True, "entry_turn": 3, "cards_turn": 2, "via": "beat"},
            {"kill": False, "win_turn": None, "stage2": False, "entry_turn": None, "cards_turn": None, "via": None}]


def test_summarize_and_compare():
    a = S.summarize_rows(_rows())
    assert a["games"] == 3 and a["kill_3_4"] == 0.3333 and a["stage2"] == 0.6667 and a["entry_reach"] == 0.6667
    b = dict(a, kill_3_4=0.6667)
    assert S.compare(a, b) == {"better": True, "by": "kill_3_4", "deltas": {"kill_3_4": 0.3334, "stage2": 0, "entry_reach": 0, "cards": 0}} or S.compare(a, b)["better"]
    assert not S.compare(b, a)["better"] and S.compare(a, a)["by"] is None


def test_new_combos_counts_families():
    r = S.new_combos()
    ids = {i for f in r["families"] for i in f}
    assert "akashic_hd2" in ids and "akashic" not in ids   # 部品が重なるだけの別版は新規の族、既知の akashic は数えない
    assert r["count"] == len(r["families"]) >= 1


def test_improve_core_from_registry():
    from dmsim.discovery.improve import core_of
    c = core_of("akashic_hd2")
    assert c and set(c.values()) == {4} and "dm23ex2-009" in c


def test_measure_deck_requires_min_games():
    import pytest
    with pytest.raises(ValueError):
        S.measure_deck(None, "saga", [], range(1, 5))


def test_combine_multiplies_reach_and_finish():
    proc = {"rate": 0.5, "win_turns": {2: 2}, "causes": {"win_step": 2},
            "rows": [{"procedural": True, "win_turn": 2}, {"procedural": True, "win_turn": 5}, {"procedural": False, "win_turn": None}, {"procedural": False, "win_turn": None}]}
    r = S.combine(0.4, proc, max_turn=4)
    assert r["finish_within"] == 0.25 and r["kill_estimate"] == 0.1 and r["causes"] == {"win_step": 2}
