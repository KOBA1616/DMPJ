# -*- coding: utf-8 -*-
"""第684弾: cost_reduction_by_missing_shields — 自分のシールドの数が５より
少ない分だけ唱えるコストが少なくなる＋次のうちいずれか１つを選ぶ。

対象: dm23ex2-051 ロスト・チョイス（闇 / コスト8、呪文）。text は公式行に
一致（by_product 23ex2.jsonl）。同名別刷りなし。

形: 新語彙なし（defs.py の count_spec に max/min の経路を足す検証のみの
変更つき。スキーマは不変で card.schema.json の再生成差分なし）。
- コスト軽減は static zone: hand＋affects: self＋mod cost {amount: -1,
  count: {max: [0, {sum: [5, {mul: [-1, {count: {zone: shield,
  owner: you}}]}]}]}}（第679弾の闇鍋男形。count_spec は sum/mul の
  経路しか持たなかったため max/min を追加した。シールド5枚超えでも
  軽減が負にならないよう max: 0 で下限を付ける。count_of は max/min
  を _EXPR_KEYS 経由で既に評価できた）。
- モード選択は op: modal（コオニ童子の先例。choose_mode 決定で選ぶ）。
- モードA「相手は自身の手札をすべて捨てる」は op: discard マクロ
  （move reason: discard へ展開。count: all）。
- モードB「自分のシールド１つにつき、相手は自身のシールドを１つ選ぶ。
  選ばれなかった相手のシールドをすべてブレイクする」は choose
  {chooser: opp, count: {count: {zone: shield, owner: you}}}＋break
  {count: {count: {zone: shield, owner: opp, exclude: {ref: keep}}}}
  （第492弾の break_all_except 確立形）。

テスト上の注意:
- pay_cost の測定は setup 直後の e.chars_ro(cid)["pay_cost"] で行う
  （第634弾の形）。シールド枚数は setup の shield 指定で変える
  （shield: [] で0枚。指定しないと5枚のフィラーが置かれる）。
- 唱える時は main で play:T1626 を選ぶ。マナは闇の T082（コスト3）。
  支払いの組み合わせが1通りしかないと pay_mana 決定自体が出ない。
- choose_mode 決定は kind "choose_mode" で来る。モードは書かれた順に
  mode:0 / mode:1。
- モードBのシールド選択は相手（player 1）の choose_cards 決定で来る。
  ドライバは min 枚だけ先頭から答える（どれを残しても結果の枚数は同じ）。
- ブレイクされたシールドは手札へ行く。フィラー T003 に S・トリガーは
  無いため宣言は出ない。
- 先手のターン1にはドローが無い（500.6）。初期手札は指定分のみ。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1626 = {
    "id": "T1626", "name": "ロスト・チョイス型",
    "types": ["spell"], "civs": ["darkness"],
    "cost": 8, "mana": 1,
    "text": ("この呪文を唱えるコストは、自分のシールドの数が５より少ない分だけ少なくなる。\n"
             "次のうちいずれか１つを選ぶ。\n"
             "▶相手は自身の手札をすべて捨てる。\n"
             "▶自分のシールド１つにつき、相手は自身のシールドを１つ選ぶ。こうして選ばれなかった相手のシールドをすべてブレイクする。"),
    "abilities": [
        {"kind": "static", "zone": "hand", "affects": "self",
         "mod": {"cost": {"amount": -1,
                          "count": {"max": [0, {"sum": [5, {"mul": [-1, {"count": {"zone": "shield", "owner": "you"}}]}]}]}}}},
    ],
    "spell": [
        {"op": "modal",
         "modes": [
             [{"op": "discard",
               "select": {"zone": "hand", "owner": "opp", "count": "all"}}],
             [{"op": "choose",
               "select": {"zone": "shield", "owner": "opp",
                          "count": {"count": {"zone": "shield", "owner": "you"}},
                          "chooser": "opp"},
               "as": "keep"},
              {"op": "break", "player": "opp",
               "count": {"count": {"zone": "shield", "owner": "opp",
                                   "exclude": {"ref": "keep"}}}}],
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _drive(e, stop, casts=None, mode=None, limit=800):
    """main で casts の順に唱える。choose_mode には mode を答える。
    choose_cards は min 枚だけ先頭から答える。"""
    casts = list(casts or [])
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d.get("player") == 0 and casts:
            want = f"play:{casts[0]}"
            if want in keys:
                e.answer([keys.index(want)])
                casts.pop(0)
                if stop(e):
                    return
                continue
        if kind == "choose_mode":
            assert mode is not None, "mode を指定すること"
            e.answer([mode])
            if stop(e):
                return
            continue
        if kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot684_parse():
    d = find(PROTO, "T1626")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1626
    parse_card(d, TABLES)


def test_pilot684_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1626)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot684_invalid_forms():
    bad = copy.deepcopy(FORM_T1626)
    bad["abilities"][0]["mod"]["cost"]["amount"] = "one"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1626)
    bad2["spell"][0]["modes"] = "one"
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def _setup_cost(rules, shields):
    return setup(rules,
                 {"hand": ["T1626"], "shield": ["T001"] * shields},
                 {"shield": ["T001"] * 5},
                 filler="T003", deck_size=20)


def test_pilot684_pay_cost_by_shields(rules):
    """pay_cost: シールド5枚→8、3枚→6、0枚→3。"""
    for n, want in ((5, 8), (3, 6), (0, 3)):
        e = _setup_cost(rules, n)
        cid = next(c for c in e.zlist("hand", 0)
                   if e.s.cards[c].defn == "T1626")
        assert e.chars_ro(cid)["pay_cost"] == want
        assert e.chars_ro(cid)["cost"] == 8


def test_pilot684_mode_discard_all(rules):
    """モードA: 相手の手札をすべて捨てる（シールド5枚でコスト8）。"""
    e = setup(rules,
              {"hand": ["T1626"], "mana": ["T082"] * 8,
               "shield": ["T001"] * 5},
              {"hand": ["T003", "T003"], "shield": ["T001"] * 5},
              filler="T003", deck_size=20)
    # 停止は相手の墓地で取る（手札は相手ターン開始ドローで1枚増えるため、
    # 手札0枚の瞬間を決定の区切りで捉えられない。ドローは charge 決定より先）。
    _drive(e, lambda e: len(e.zlist("graveyard", 1)) == 2,
           casts=["T1626"], mode=0)
    assert len(e.zlist("hand", 1)) == 1  # 捨てた2枚＋ターン開始ドロー1枚
    assert len(e.zlist("graveyard", 1)) == 2
    assert len(e.zlist("graveyard", 0)) == 1  # 唱えた呪文自身


def test_pilot684_mode_break_unkept(rules):
    """モードB: 自分のシールド3枚につき相手は3枚残し、残り2枚をブレイクする。"""
    e = setup(rules,
              {"hand": ["T1626"], "mana": ["T082"] * 6,
               "shield": ["T001"] * 3},
              {"shield": ["T001"] * 5},
              filler="T003", deck_size=20)
    _drive(e, lambda e: len(e.zlist("shield", 1)) == 3,
           casts=["T1626"], mode=1)
    assert len(e.zlist("shield", 1)) == 3
    assert len(e.zlist("hand", 1)) == 3  # ブレイクされた2枚＋相手ターン開始ドロー1枚
    assert len(e.zlist("graveyard", 0)) == 1  # 唱えた呪文自身
