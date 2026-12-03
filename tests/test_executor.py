"""手順実行器（dmsim/eval/executor.py）の軽い単体テスト。対局を回す測定は重いので、手順の読み方だけ確かめる。"""
from dmsim.eval import executor as X


def test_core_key_and_noise():
    core = {"dm23ex2-009"}
    assert X._core_key(["play:dm23ex2-009:1"], core) and not X._core_key(["charge:dm01-090"], core)
    assert X._noise("charge", ["charge:dm01-090"], core) and not X._noise("main", ["pass"], core)
    assert not X._noise("attack", ["attack:dm01-090"], core)


def test_tail_cycle_detects_repeated_lap():
    lap = [["main", ["play:a"]], ["choose_mode", ["mode:1"]]]
    assert X.tail_cycle([["charge", ["c"]]] + lap * 3) == lap
    assert X.tail_cycle([["charge", ["c"]]] + lap) is None   # 1周だけは周と見なさない
