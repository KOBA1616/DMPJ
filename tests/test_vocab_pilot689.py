# -*- coding: utf-8 -*-
"""第689弾: cast_condition — 唱える条件（相手のシールドが自分より多い間だけ唱えられる）。

対象: dmpcd03-b04 憎悪と怒りの獄門（闇/火 / コスト6、呪文）。
text は公式行に一致（by_product pcd03.jsonl）。

新語彙: 面の宣言 cast_if（cond。条件を満たす間だけ唱えられる。
第689弾）。defs の Face/CardDef＋cond 検証＋schema.py の face
properties＋card.schema.json 再生成＋turn.py の _can_play_face
の門番（action == "cast" の時だけ評価。free_if と同形）＋
dataaudit の _STRUCT_FIELDS のセット。Rust 側に cast_if の実装
は無く、_is_plain_spell が面の全フィールドを既定値と照合する
ためこのカードは _is_plain から外れて Python フォールバックに
なる（free_if と同じ扱い）。Rust スタンプは再記録しない（第654弾
と同一の扱い）。

形:
- cast_if: {cmp: [{count: {zone: shield, owner: opp}}, ">",
  {count: {zone: shield, owner: you}}]}（「相手のシールドが
  自分のより多ければ」）。
- 主効果: choose（chooser: opponent、count は自分のシールド枚数
  の式）で相手が自分のシールドと同数のシールドを選び as: kept、
  残りは move {to: hand, reason: return, count: all}（シールド→
  手札は reason: return の確立形。exclude はゾーン経路の候補に
  効く）。

テスト上の注意:
- 多色コスト6の支払いは闇マナ1＋火マナ1＋任意4枚。pay_mana の
  決定は汎用回答（先頭 min 枚）で足りる。
- 相手の choose は choose_shields で来る。汎用回答（先頭 min 枚）
  で足りる。
- 停止条件は相手の手札・シールド枚数。相手のターン開始ドロー
  より前に止まるよう、解決直後の advance で照合が入る。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1635 = {
    "id": "T1635", "name": "憎悪と怒りの獄門型",
    "types": ["spell"], "civs": ["darkness", "fire"],
    "cost": 6, "mana": 1,
    "cast_if": {
        "cmp": [
            {"count": {"zone": "shield", "owner": "opp"}},
            ">",
            {"count": {"zone": "shield", "owner": "you"}},
        ],
    },
    "spell": [
        {"op": "choose",
         "select": {"zone": "shield", "owner": "opp",
                    "chooser": "opponent",
                    "count": {"count": {"zone": "shield", "owner": "you"}}},
         "as": "kept"},
        {"op": "move",
         "select": {"zone": "shield", "owner": "opp",
                    "exclude": {"ref": "kept"}, "count": "all"},
         "to": "hand", "reason": "return"},
    ],
    "text": ("相手のシールドが自分のより多ければ、この呪文を唱えることができる。\n"
             "自分のシールドと同じ数のシールドを、相手は自身のシールドゾーンから選ぶ。"
             "相手は残りのシールドを手札に加える。"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _drive(e, plan, stop, limit=1200):
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        if stop(e):
            return d
        plan(d, [o["key"] for o in d["options"]])
        if stop(e):
            return d
    raise AssertionError("plan never stopped")


def _generic(d, keys, e):
    if d["kind"] == "pay_mana":
        e.answer(list(range(d["min"])))
    elif d["kind"] == "block" and "no_block" in keys:
        e.answer([keys.index("no_block")])
    elif d["kind"] == "choose_breaker":
        e.answer([max(range(len(keys)),
                      key=lambda i: int(keys[i].split(":")[1]))])
    elif d["kind"] == "choose_shields":
        e.answer(list(range(d["min"])))
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d.get("min", 0))))


def test_pilot689_parse():
    d = find(PROTO, "T1635")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1635
    parse_card(d, TABLES)


def test_pilot689_form_matches_json_schema():
    import json
    import pathlib
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1635)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot689_invalid_forms():
    bad = copy.deepcopy(FORM_T1635)
    bad["cast_if"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1635)
    bad2["cast_if"] = {"nope": True}
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot689_gate_open_and_shields_split(rules):
    """条件成立（相手シールド5＞自分2）: 唱えられる。相手が2枚を選び、
    残り3枚が相手の手札へ。自分のシールドは2枚のまま。"""
    e = setup(rules,
              {"hand": ["T1635"], "shield": ["T001"] * 2,
               "mana": ["T1444", "T1534", "T001", "T001", "T001", "T001"]},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    state = {"cast": False}

    def plan(d, keys):
        if d["kind"] == "main" and d.get("player") == 0 \
                and not state["cast"]:
            assert "play:T1635" in keys
            e.answer([keys.index("play:T1635")])
            state["cast"] = True
            return
        _generic(d, keys, e)

    def stop(e):
        # 解決と相手のターン開始ドローが同じ advance() で起きるため、
        # 手札は 3（移動分）＋1（ドロー）＝4枚で止める（第685弾と同じ
        # 段取り。相手の charge 決定で照合する）。
        return len(e.zlist("shield", 1)) == 2 \
            and len(e.zlist("graveyard", 0)) == 1

    _drive(e, plan, stop)
    assert state["cast"] is True
    assert len(e.zlist("shield", 0)) == 2
    assert len(e.zlist("hand", 1)) == 4  # 移動3枚＋ターン開始ドロー1枚
    assert len(e.zlist("shield", 1)) == 2
    assert len(e.zlist("graveyard", 0)) == 1  # 解決した呪文


def test_pilot689_gate_closed(rules):
    """条件不成立（相手シールド2＜自分5）: main の選択肢に
    play:T1635 が出ない。"""
    e = setup(rules,
              {"hand": ["T1635"], "shield": ["T001"] * 5,
               "mana": ["T1444", "T1534", "T001", "T001", "T001", "T001"]},
              {"shield": ["T001"] * 2},
              filler="T001", deck_size=20)
    seen = {"main": False}

    for _ in range(200):
        d = e.advance()
        assert d is not None, "game ended"
        if d["kind"] == "main" and d.get("player") == 0:
            assert "play:T1635" not in [o["key"] for o in d["options"]]
            seen["main"] = True
            return
        _generic(d, [o["key"] for o in d["options"]], e)
    raise AssertionError("main never came")
