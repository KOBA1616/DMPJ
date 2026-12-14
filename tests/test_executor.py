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


def test_pick_matches_by_role():
    core, ids = {"c1"}, {"c1", "f1", "f2", "f3"}
    assert X.pick(["hand:f1:0"], ["hand:f2:0", "hand:c1:0"], core, ids) == [0]          # 穴埋めどうしは役割が同じ
    assert X.pick(["hand:c1:0"], ["hand:f2:0", "hand:c1:0"], core, ids) == [1]          # 中核の札は同じ札だけ
    assert X.pick(["hand:c1:0"], ["hand:f2:0"], core, ids) is None
    assert X.pick(["mana:f1,f2"], ["mana:f2,f3", "pass"], core, ids) == [0]


def test_execute_accepts_start_engine():
    import inspect
    assert "start" in inspect.signature(X.execute).parameters   # 通常開幕から M に着いた局面を渡せる


def test_roles_treat_filler_tokens_as_cards():
    from dmsim.search import roles as R
    assert R.pick(["hand:win:0"], ["hand:T001:0"], {"core"}, {"core", "win"}) == [0]   # 引いた札が filler に変わっても役割で当てはまる


def test_execute_normalizes_bare_card_origin():
    """登録簿の証明書には起点が札 ID だけのもの(ジャシン帝の閉路)がある。execute は攻撃の起点キーに直して使う。"""
    import inspect
    assert 'origin_key(cert["origin"])' in inspect.getsource(X.execute)


def test_execute_has_wait_and_over_turn_guard():
    import inspect
    assert inspect.signature(X.execute).parameters["wait"].default is True   # 引き待ちは既定有効
    assert 'cause="over_turn"' in inspect.getsource(X.execute)   # max_turn 超えの勝ちは数えない


def test_default_answer_covers_order_cards():
    d = {"kind": "order_cards", "options": [{"key": "a"}, {"key": "b"}, {"key": "c"}], "min": 3, "max": 3}
    assert X._default_answer(d) == [0, 1, 2]   # 自然な到達局面で保留中の並べ替えは、全部をそのままの順で答える（以前は [0] で IllegalAnswer）
    assert X._default_answer({"kind": "main", "options": [{"key": "play:x"}, {"key": "pass"}]}) == [1]
