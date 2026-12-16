"""phase27p_prod_train の複数デッキ・4T キル率ガード（kb1616 再学習用）の軽い検査。"""
import pytest

from tools.phase27p_prod_train import (KINDS, parse_mix, resolve_decks,
                                       select_checkpoint_kill4)


def test_targets_resolve_to_three_measurement_decks():
    names = [n for n, _ in resolve_decks("targets")]
    assert names == ["saga_user_v1", "jashin_abyss_user1", "jashin_abyss_user2"]
    assert all(len(d) == 40 for _, d in resolve_decks("targets"))


def test_mix_accepts_trigger_and_normalizes():
    mix = parse_mix("mirror=1,trigger=3")
    assert "trigger" in KINDS
    assert mix["trigger"] == pytest.approx(0.75)
    with pytest.raises(ValueError):
        parse_mix("nope=1")


def test_kill4_selection_prefers_kill4_then_win8_then_later():
    curve = [
        {"games": 0, "kill4": 0.5, "win8": 0.9},   # 0 局点は候補にしない
        {"games": 200, "kill4": 0.1, "win8": 0.3},
        {"games": 400, "kill4": 0.1, "win8": 0.5},
        {"games": 600, "kill4": 0.1, "win8": 0.5},
        {"games": 800, "kill4": 0.0, "win8": 0.9},
    ]
    assert select_checkpoint_kill4(curve)["selected_games"] == 600
