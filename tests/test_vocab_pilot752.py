"""第752弾パイロット: conditional_resummon（破壊された時、それがアンタップしていたら墓地から出す）。

実カード dmrp11-094 バック“BRL”ウッキー:
「このクリーチャーが破壊された時、それがアンタップしていたら、
自分の墓地からバトルゾーンにタップして出す」

形: 新語彙なし。破壊時点のタップ状態は、イベントの lki（移動直前の姿）を
読む確立した条件 if: {subject_tapped: false} で判定する（第330弾。
墓地に置かれた後の姿はアンタップに戻っているため、exists 等で現在の姿を
見ると判定を誤る）。墓地にいる自分自身は ref: self_moved（離れた後の姿）
で指し、move {to: bz, reason: put, tapped: true} でタップして出す。

T1737 ウッキー型で検証する。破壊は相手の全体破壊呪文 T500 で行う:
(1) アンタップのまま破壊される → 墓地からタップして戻る。
(2) 攻撃してタップした後に破壊される → 戻らず墓地に残る（対照）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

_ABILITY = {
    "kind": "trigger",
    "when": {"event": "move", "from": "bz", "to": "graveyard",
             "reason": "destroy", "subject": "self"},
    "if": {"subject_tapped": False},
    "effect": [
        {"op": "move",
         "select": {"ref": "self_moved", "count": "all"},
         "to": "bz", "reason": "put", "tapped": True},
    ],
}

FORM_DMRP11_094 = {
    "id": "dmrp11-094",
    "name": "バック“BRL”ウッキー",
    "types": ["creature"],
    "civs": ["fire"],
    "cost": 3,
    "power": 2000,
    "races": ["ビートジョッキー"],
    "mana": 1,
    "text": "このクリーチャーが破壊された時、それがアンタップしていたら、自分の墓地からバトルゾーンにタップして出す。",
    "abilities": [_ABILITY],
    "source": {"official": "dmrp11-094", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot752_parse():
    parse_card(copy.deepcopy(FORM_DMRP11_094), TABLES)
    parse_card(find(PROTO, "T1737"), TABLES)


def test_pilot752_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    import pathlib
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMRP11_094)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot752_invalid_forms():
    bad = copy.deepcopy(FORM_DMRP11_094)
    bad["abilities"][0]["effect"][0]["to"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMRP11_094)
    bad["abilities"][0]["if"]["subject_tapped"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _drive(e, attack_first, gen0, casts_wanted=1):
    """相手に T500 を casts_wanted 回唱えさせて流す。観測結果を dict で返す。

    戻ったカードのタップ状態は、相手ターン中に戻った直後でないと
    観測できない（自分のターン開始のアンタップで解ける）。1回目の
    破壊の解決後に相手の main 判断が来た時点で、世代（gen）が増えて
    場に戻ったカードの状態を記録する。
    """
    s = e.s
    casts = 0
    attacked = False
    info = {"returned_tapped": None, "casts": 0}
    for _ in range(600):
        d = e.advance()
        if d is None or s.result is not None:
            return info
        if casts >= 1 and info["returned_tapped"] is None:
            back = [c for c in _bz_cards(e, 0)
                    if c.defn == "T1737" and c.gen > gen0]
            if back:
                info["returned_tapped"] = back[0].tapped
        kind = d["kind"]
        opts = d["options"]
        keys = [o["key"] for o in opts]
        if kind == "main" and d["player"] == 1 and casts < casts_wanted \
                and "play:T500" in keys:
            casts += 1
            info["casts"] = casts
            e.answer([keys.index("play:T500")])
        elif kind == "attack" and d["player"] == 0 and attack_first \
                and not attacked and "attack:T1737:player" in keys:
            attacked = True
            e.answer([keys.index("attack:T1737:player")])
        elif kind == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if casts >= casts_wanted and s.active == 0:
            return info
    return info


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.s.zones[zone][p]]


def _bz_cards(e, p):
    return [e.s.cards[c] for c in e.s.zones["bz"][0]
            if e.s.cards[c].owner == p]


def _setup(rules, p1_hand=("T500",), p1_mana=5):
    return scenario.build(rules, {
        "p0": {"bz": ["T1737"], "deck": ["T001"] * 8,
               "shield": ["T001"] * 3},
        "p1": {"hand": list(p1_hand), "mana": ["T008"] * p1_mana,
               "deck": ["T001"] * 8, "shield": ["T001"] * 3},
        "seed": 5})


def test_pilot752_destroyed_untapped_returns_tapped(rules):
    e = _setup(rules)
    info = _drive(e, attack_first=False, gen0=_bz_cards(e, 0)[0].gen)
    cards = _bz_cards(e, 0)
    assert [c.defn for c in cards] == ["T1737"]   # 墓地から戻った
    assert _defns(e, "graveyard", 0) == []
    # タップして出ることは次のテスト（二度目の破壊で戻らない）で確認する。
    # 1回だけの解決では、戻った直後の相手の判断が無く、自分のターン
    # 開始のアンタップを過ぎてからしか観測できないため。


def test_pilot752_returned_tapped_destroyed_again_stays(rules):
    # 戻ったカードはタップしているので、同じターンにもう一度破壊
    # されると今度は戻らない（タップして出ることの帰結で確認する）
    e = _setup(rules, p1_hand=("T500", "T500"), p1_mana=10)
    info = _drive(e, attack_first=False, gen0=_bz_cards(e, 0)[0].gen,
                  casts_wanted=2)
    assert info["casts"] == 2
    assert info["returned_tapped"] is True
    assert _bz_cards(e, 0) == []
    assert _defns(e, "graveyard", 0) == ["T1737"]


def test_pilot752_destroyed_tapped_stays_in_graveyard(rules):
    e = _setup(rules)
    info = _drive(e, attack_first=True, gen0=_bz_cards(e, 0)[0].gen)
    assert info["returned_tapped"] is None        # 戻りは起きていない
    assert _bz_cards(e, 0) == []                  # タップしていたので戻らない
    assert _defns(e, "graveyard", 0) == ["T1737"]
