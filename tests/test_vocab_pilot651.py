"""第651弾: reveal_until_put（dmr05-s03 偽りの名オレオレ・ライオネル）。

- 攻撃誘発 → ガチンコ・ジャッジ（1回）→ 勝てば「ブロッカー」を持つ
  クリーチャーが出るまで山札を表向きにし、出てもよい（may）→ シャッフル。
- partial の unsupported 句は公式全文に無い条件（「自分の進化では
  ないクリーチャーが攻撃する時、それがこのターン最初の攻撃であれば」）
  を含む誤記録だった。公式全文（by_product）で解く（gap ラベル誤記録
  の教訓。第641弾と同型）。
- 既存の確立形の組合せ: 攻撃誘発＋gachinko（dm26ex4-sec011・
  dm23ex1-001）、if {cmp: [{var: wins}, '>=', 1]}（同上）、
  reveal_until＋may＋move（第644弾型の may 形）、shuffle。
- テスト上の注意: 先手のターン1にはドローが無い（500.6）ため、指定
  した山札トップ（リストの末尾）がそのままガチンコの判定札になる。
  ガチンコは勝敗に関わらず判定札を山札の下へ移すため、reveal_until
  の公開は判定札の次のカードから始まる。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import copy  # noqa: E402
import json  # noqa: E402
import pathlib  # noqa: E402

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()


@pytest.fixture(scope="module")
def rules():
    return full_rules()


FORM_1576 = {
    "id": "T1576",
    "name": "偽りの名オレオレ・ライオネル",
    "types": ["creature"],
    "civs": ["light"],
    "cost": 7,
    "power": 8500,
    "races": ["エンジェル・コマンド", "アンノウン"],
    "mana": 1,
    "text": "ブロッカー\n\n    このクリーチャーが攻撃する時、相手とガチンコ・ジャッジする。自分が勝ったら、「ブロッカー」を持つクリーチャーが出るまで自分の山札の上からカードをすべてのプレイヤーに見せ、そのクリーチャーをバトルゾーンに出してもよい。その後山札をシャッフルする。（ガチンコ・ジャッジ：各プレイヤーは自身の山札の上から１枚目を見せ、それを一番下に置く。そのカードのコストが相手以上であれば、自分の勝ちとする）\n\n    W・ブレイカー",
    "keywords": ["blocker", "double_breaker"],
    "abilities": [
        {
            "kind": "trigger",
            "when": {"event": "attack", "subject": "self"},
            "effect": [
                {"op": "gachinko", "times": 1, "as": "wins"},
                {
                    "op": "if",
                    "cond": {"cmp": [{"var": "wins"}, ">=", 1]},
                    "then": [
                        {
                            "op": "reveal_until",
                            "filter": {
                                "types": ["creature"],
                                "keyword": "blocker",
                            },
                            "as": "hit",
                            "rest_as": "rest",
                        },
                        {
                            "op": "may",
                            "body": [
                                {
                                    "op": "move",
                                    "select": {"ref": "hit", "count": "all"},
                                    "to": "bz",
                                    "reason": "put",
                                },
                            ],
                        },
                        {"op": "shuffle"},
                    ],
                },
            ],
        },
    ],
}


def test_pilot651_parse_and_skeleton():
    d = find(PROTO, "T1576")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1576
    parse_card(d, TABLES)


def test_pilot651_form_matches_json_schema():
    import jsonschema
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1576)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot651_invalid_forms():
    bad = copy.deepcopy(FORM_1576)
    bad["abilities"][0]["effect"][0]["times"] = "one"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_1576)
    bad2["abilities"][0]["effect"][1]["cond"]["cmp"][1] = ">>"
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def _bz_top_defns(e, p):
    return [e.s.cards[c].defn for c in e.s.zones["bz"][p]]


def _in_zone(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.s.zones[zone][p])


def _drive(rules, deck0, deck1, may_answer=True):
    """T1576 で攻撃し、ガチンコ→reveal_until→may→shuffle を進める。

    攻撃誘発の解決が終わると攻撃本体の choose_shields が提示されるので
    そこで止めて返す。state には may が提示されたか（saw_may）と
    攻撃回数（attacked）を入れる。山札リストは末尾がトップ。
    """
    e = setup(rules,
              {"bz": ["T1576"], "shield": ["T001"] * 5, "deck": deck0},
              {"shield": ["T001"] * 5, "deck": deck1},
              filler="T001", deck_size=20)
    state = {"saw_may": False, "attacked": 0}
    for _ in range(400):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "choose_shields":
            return e, state
        if kind == "yes_no":
            state["saw_may"] = True
            e.answer([0 if may_answer else 1])
        elif kind == "attack" and d.get("player") == 0:
            if "attack:T1576:player" in keys:
                e.answer([keys.index("attack:T1576:player")])
                state["attacked"] += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d.get("player") == 0:
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("choose_shields に到達しなかった")


def test_pilot651_win_and_put(rules):
    """勝ち: 山札トップ T1540（コスト11）対 相手 T001（コスト2）。
    判定札が下へ行き、T001・T001 を公開して T004（ブロッカー）を当て、
    may で yes → T004 がバトルゾーンに出る。山札は T004 が出たぶん
    23枚になる。"""
    e, st = _drive(rules,
                   ["T004", "T001", "T001", "T1540"],
                   ["T001"], may_answer=True)
    assert st["attacked"] == 1
    assert st["saw_may"]
    assert _in_zone(e, "bz", 0, "T004")
    assert _in_zone(e, "deck", 0, "T1540")
    assert len(e.zlist("deck", 0)) == 23


def test_pilot651_win_and_decline(rules):
    """勝ち・may で no: T004 は山札に残り、シャッフルだけ行われる。
    山札は24枚のまま。"""
    e, st = _drive(rules,
                   ["T004", "T001", "T001", "T1540"],
                   ["T001"], may_answer=False)
    assert st["attacked"] == 1
    assert st["saw_may"]
    assert not _in_zone(e, "bz", 0, "T004")
    assert _in_zone(e, "deck", 0, "T004")
    assert len(e.zlist("deck", 0)) == 24


def test_pilot651_lose_no_reveal(rules):
    """負け: 山札トップ T001（コスト2）対 相手 T1540（コスト11）。
    may は提示されず、T004 は山札に残り、シールドはまだ5枚。"""
    e, st = _drive(rules,
                   ["T004", "T001", "T001", "T001"],
                   ["T1540"], may_answer=True)
    assert st["attacked"] == 1
    assert not st["saw_may"]
    assert not _in_zone(e, "bz", 0, "T004")
    assert _in_zone(e, "deck", 0, "T004")
    assert len(e.zlist("shield", 0)) == 5
    assert len(e.zlist("deck", 0)) == 24


def test_pilot651_win_no_blocker(rules):
    """勝ち・ブロッカー無し: 山札を全部公開しても当たらず、may は
    空振りし、シャッフルだけ行われる。場は T1576 のみ。"""
    e, st = _drive(rules,
                   ["T001", "T001", "T001", "T1540"],
                   ["T001"], may_answer=True)
    assert st["attacked"] == 1
    assert st["saw_may"]
    assert sorted(_bz_top_defns(e, 0)) == ["T1576"]
    assert len(e.zlist("deck", 0)) == 24
