# -*- coding: utf-8 -*-
"""第717弾: name_declaration（グルデムボウ型）

対象: T1699 グルデムボウ型（闇、コスト6、パワー6000、
デーモン・コマンド・ドラゴン、W・ブレイカー）。
「このクリーチャーをバトルゾーンに出した時、カード名をひとつ選んで
言う。その後、自分の山札の上から５枚をすべてのプレイヤーに見せる。
その中から、選んだ名前を持つカードをすべて手札に加え、残りを自分の
墓地に置く。W・ブレイカー（このクリーチャーはシールドを２枚ブレイク
する）」

形: 新語彙なし（既存語彙の組み合わせ。宣言プリミティブは第3段で
既に実装済み）。
- choose_name {as: declared_name}（op 既存。候補は対戦中の全カード名。
  選んだ名前は GameState.declares に入る）。
- reveal_until {filter: {name: {declared: declared_name}}, count: 5,
  limit: 5, as: hit, rest_as: rest}。count 5・limit 5 の併用で、山札の
  上から5枚ちょうどを公開し、名前が合うものを hit、合わないものを
  rest に分ける。filter の name は FILTER_EXPR_KEYS にあり {declared:}
  の受け口として設計済み（バンドB U3）。reveal_until は filter の dict
  値を解決時に eval_expr で畳み込んでから filter_match に渡す。
- move {select: {ref: hit, count: all}, to: hand, reason: put}
  ＋ move {select: {ref: rest, count: all}, to: graveyard, reason: put}
  （reveal_until の後段の確立形。第199弾の dm26ex4-030 と同一）。

T1699 の実挙動: (1) 山札の上5枚 [T001, T008, T001, T016, T019]
で「試験用ダミー」を宣言すると、手札に T001 が2枚、墓地に T008・
T016・T019 が置かれ、山札は15枚になる。(2) 上5枚に無い名前
「知識の泉」を宣言すると、5枚すべてが墓地に置かれ、手札は増えない。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1699 = {
    "id": "T1699", "name": "グルデムボウ型",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 6, "power": 6000, "races": ["デーモン・コマンド・ドラゴン"],
    "mana": 1, "keywords": ["double_breaker"],
    "text": ("このクリーチャーをバトルゾーンに出した時、カード名をひとつ選んで言う。"
             "その後、自分の山札の上から５枚をすべてのプレイヤーに見せる。"
             "その中から、選んだ名前を持つカードをすべて手札に加え、残りを自分の墓地に置く。"
             "W・ブレイカー（このクリーチャーはシールドを２枚ブレイクする）"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose_name", "as": "declared_name"},
             {"op": "reveal_until",
              "filter": {"name": {"declared": "declared_name"}},
              "count": 5, "limit": 5, "as": "hit", "rest_as": "rest"},
             {"op": "move",
              "select": {"ref": "hit", "count": "all"},
              "to": "hand", "reason": "put"},
             {"op": "move",
              "select": {"ref": "rest", "count": "all"},
              "to": "graveyard", "reason": "put"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot717_parse():
    d = find(PROTO, "T1699")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1699
    parsed = parse_card(d, TABLES)
    assert parsed.types == ["creature"]
    # double_breaker のキーワード展開が static を先頭に1件追加する
    assert len(parsed.abilities) == 2
    assert parsed.abilities[0]["kind"] == "static"
    assert parsed.abilities[0]["mod"] == {"breaks": 2}
    assert parsed.abilities[1]["kind"] == "trigger"


def test_pilot717_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1699)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot717_invalid_forms():
    bad = copy.deepcopy(FORM_T1699)
    del bad["abilities"][0]["effect"][0]["as"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1699)
    bad["abilities"][0]["effect"][1]["limitz"] = 5
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1699)
    bad["abilities"][0]["effect"][1]["filter"]["name"] = {"declared": 123}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, player))


def _run_cip(rules, declare_name, max_steps=400):
    """T1699 を手札から召喚し、CIP で declare_name を宣言する。
    山札の上5枚は [T001, T008, T001, T016, T019] に固定する。
    解決後の相手の charge 決定で止めて返す。CIP 解決後、手札に残る
    T001 はマナが無く出せないため main は省略され、T1699 は召喚酔い
    で攻撃できないため攻撃決定も出ず、相手ターンへ進む（第635弾と
    同一）。相手の charge 時点では自分の手札・墓地・山札は確定済み。"""
    e = setup(rules,
              {"hand": ["T1699"], "mana": ["T008"] * 6,
               "deck": ["T001", "T001", "T008", "T016", "T019"]},
              {},
              filler="T003", deck_size=20)
    # 山札の上5枚を指定順に固定する（第147弾と同一の並べ直し）
    z = e.s.zones["deck"][0]
    tops = []
    for defn in ("T001", "T008", "T001", "T016", "T019"):
        cid = next(c for c in z if e.s.cards[c].defn == defn)
        z.remove(cid)
        tops.append(cid)
    e.s.zones["deck"][0] = tops + z
    assert [e.s.cards[c].defn for c in e.s.zones["deck"][0][:5]] == [
        "T001", "T008", "T001", "T016", "T019"]
    declared = {}
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and d.get("player") == 1 and declared:
            return e
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main" and d.get("player") == 0:
            if "play:T1699" in keys:
                e.answer([keys.index("play:T1699")])
            else:
                e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_name":
            names = [o["name"] for o in d["options"]]
            assert declare_name in names, names[:10]
            declared["name"] = declare_name
            e.answer([names.index(declare_name)])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("解決後の自分の決定に到達しなかった")


def test_pilot717_matching_names_to_hand_rest_to_graveyard(rules):
    """上5枚のうち宣言名と合う2枚が手札へ、残り3枚が墓地へ。"""
    e = _run_cip(rules, "試験用ダミー")
    assert _defns(e, "hand", 0) == ["T001", "T001"]
    assert _defns(e, "graveyard", 0) == ["T008", "T016", "T019"]
    assert len(e.s.zones["deck"][0]) == 15


def test_pilot717_no_match_all_to_graveyard(rules):
    """上5枚に無い名前を宣言すると、5枚すべてが墓地へ。手札は増えない。"""
    e = _run_cip(rules, "知識の泉")
    assert _defns(e, "hand", 0) == []
    assert _defns(e, "graveyard", 0) == ["T001", "T001", "T008", "T016", "T019"]
    assert len(e.s.zones["deck"][0]) == 15
