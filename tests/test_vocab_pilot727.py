# -*- coding: utf-8 -*-
"""第727弾: conditional_s_trigger_grant（このターン中に自分の
クリーチャーが出ていれば、シールドゾーンにあるこの呪文に
「S・トリガー」を与える）— 新語彙なし（既存の式 entered）

対象: T1711 禁呪型（光/闇、呪文コスト6）。実カードは
dm23rp3-004 禁呪と聖句の決断（alias 3件）。

精査時の想定は「enter 履歴フィルタの新設」だったが、実地で
確認すると式 {entered: {owner, other?, filter?}} が既にあり
（記録は events の出場記録でクリーチャーのみ・第515弾で
filter 対応済み）、条件はそのまま書ける:
- static {affects: self, zone: shield,
  if: {cmp: [{entered: {owner: you}}, ">=", 1]},
  mod: {grant: [s_trigger]}}
entered のリストはクリーチャーだけが記録されるため、
filter は不要。エンジン変更なし（turn_count の enter に
filter を足す案は、entered 式と二重になるため不採用）。

呪文本体は modal {count: 2, repeat: true} の確立形
（dm23rp1-008 荒廃と豊穣の決断と同形）。

T1711 の実挙動: (1) クリーチャーが出ていないターンでは
シールドの T1711 に s_trigger は付かない。(2) 自分の
クリーチャーが出たターンでは付く。(3) 実戦形: 相手ターンに
先に割れたシールドの S・トリガー獣（T207）が出ると、同じ
ターンに続けて割れた T1711 にも S・トリガーが付き、modal
を2回とも破壊で選んで攻撃獣2体を破壊できる。(4) 対照:
何も出ていないターンに割れると S・トリガーは付かず手札へ。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

FORM_T1711 = {
    "id": "T1711", "name": "禁呪型",
    "types": ["spell"], "civs": ["light", "darkness"],
    "cost": 6, "mana": 1,
    "abilities": [
        {"kind": "static", "affects": "self", "zone": "shield",
         "if": {"cmp": [{"entered": {"owner": "you"}}, ">=", 1]},
         "mod": {"grant": ["s_trigger"]}},
    ],
    "spell": [
        {"op": "modal", "count": 2, "repeat": True, "modes": [
            [{"op": "destroy",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]}, "count": 1}}],
            [{"op": "play_free",
              "select": {"zone": "hand", "owner": "you",
                         "filter": {"types": ["creature"],
                                    "keyword": "blocker"}, "count": 1}}],
            [{"op": "choose",
              "select": {"zone": "deck", "owner": "you", "from_top": 2,
                         "look": True, "count": "all"}, "as": "pile"},
             {"op": "move",
              "select": {"ref": "pile", "count": 1},
              "to": "shield", "reason": "charge"},
             {"op": "move",
              "select": {"ref": "pile", "count": "all"},
              "to": "graveyard", "reason": "put"}],
        ]},
    ],
    "text": ("このターン中に自分のクリーチャーが出ていれば、"
             "自分のシールドゾーンにあるこの呪文に「S・トリガー」を"
             "与える。次の中から２回選ぶ。（同じものを選んでもよい）"
             "▶相手のクリーチャーを１体選び、破壊する。"
             "▶「ブロッカー」を持つクリーチャーを１体、自分の手札から出す。"
             "▶自分の山札の上から２枚を見る。そのうちの１枚をシールド化し、"
             "もう１枚を墓地に置く。"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot727_parse():
    d = find(PROTO, "T1711")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1711
    parse_card(d, TABLES)


def test_pilot727_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1711)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot727_invalid_forms():
    bad = copy.deepcopy(FORM_T1711)
    bad["abilities"][0]["if"]["cmp"][0]["entered"]["owner"] = "me"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _cid(e, defn, zone, p=0):
    for c in e.zlist(zone, p):
        if e.s.cards[c].defn == defn:
            return c
    return None


def test_pilot727_grant_follows_entered(rules):
    """chars での観測: クリーチャーが出る前は s_trigger が
    付かず、出たあとは付く（同じターン内）。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T001", "T002"], "mana": ["T001"] * 8,
               "shield": ["T1711"], "deck": ["T001"] * 10},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 42})
    t = _cid(e, "T1711", "shield")
    assert "s_trigger" not in e.chars(t)["keywords"]
    played = False
    for _ in range(300):
        if played and _cid(e, "T001", "bz") is not None:
            break
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and "play:T001" in keys and not played:
            e.answer([keys.index("play:T001")])
            played = True
        elif kind == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert played and _cid(e, "T001", "bz") is not None
    assert "s_trigger" in e.chars(t)["keywords"]


def _drive(e, stop, limit=600):
    """汎用ドライバ: 攻撃はプレイヤーへ、S・トリガーは全て使い、
    modal は mode:0（破壊）を選び続ける。stop(e) が真になったら止める。"""
    seen = []
    for _ in range(limit):
        if stop(e):
            break
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        seen.append((kind, tuple(keys)))
        if kind == "declare_strigger":
            e.answer(list(range(len(keys))))
        elif kind == "choose_mode":
            e.answer([0])
        elif kind == "choose_cards":
            e.answer(list(range(d.get("min", 0))))
        elif kind == "attack":
            atk = [k for k in keys if k.endswith(":player")]
            if atk:
                e.answer([keys.index(atk[0])])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "yes_no":
            e.answer([keys.index("yes")] if "yes" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return seen


def _grave_defns(e):
    out = []
    for p in (0, 1):
        out += [e.s.cards[c].defn for c in e.zlist("graveyard", p)]
    return out


def test_pilot727_strigger_full_flow(rules):
    """相手ターン: 先に割れた T207（S・トリガー獣）が出ると、
    続けて割れた T1711 にも S・トリガーが付き、破壊を2回
    選んで攻撃獣2体を破壊できる。"""
    e = scenario.build(rules, {
        "p0": {"shield": ["T1711", "T207"], "deck": ["T001"] * 10},
        "p1": {"bz": ["T001", "T002"], "shield": ["T001"] * 3,
               "deck": ["T001"] * 8},
        "seed": 7})
    seen = _drive(e, stop=lambda e: "T1711" in _grave_defns(e))
    assert any(k == "declare_strigger" and any("T1711" in key for key in keys)
               for k, keys in seen)
    grave = _grave_defns(e)
    assert "T1711" in grave                    # 唱えて墓地へ
    assert grave.count("T001") >= 1 and "T002" in grave   # 攻撃獣2体を破壊
    assert _cid(e, "T207", "bz", 0) is not None   # 先に出た S・トリガー獣


def test_pilot727_control_no_entry_no_strigger(rules):
    """対照: 何も出ていないターンに割れると S・トリガーは
    付かず、T1711 は手札に加わる。"""
    e = scenario.build(rules, {
        "p0": {"shield": ["T1711"], "deck": ["T001"] * 10},
        "p1": {"bz": ["T001"], "shield": ["T001"] * 3,
               "deck": ["T001"] * 8},
        "seed": 7})
    seen = _drive(e, stop=lambda e: _cid(e, "T1711", "hand", 0) is not None)
    assert not any(k == "declare_strigger" and any("T1711" in key for key in keys)
                   for k, keys in seen)
    assert _cid(e, "T1711", "hand", 0) is not None
