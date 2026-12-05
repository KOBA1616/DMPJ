# -*- coding: utf-8 -*-
"""第687弾: conditional_tapped_state — 自身のタップ状態による条件分岐。

対象: dmrp01-008 ブロック・キング（火 / コスト6 / パワー7000、
ビートジョッキー/スペシャルズ。W・ブレイカー）。text は公式行に一致
（by_product rp01.jsonl）。

新語彙: cond {tapped: bool}（このカード自身がタップしているか。
第687弾）。defs の cond 検証＋selectors の eval_cond（face_up と
同形。env["self"] のタップ状態を直接読む）＋schema.py の cond
properties＋card.schema.json 再生成＋rustcore._simple_cond＋
Rust engine.rs eval_cond のセット。Rust スタンプは再記録しない
（第654弾と同一の扱い。_self_mods は affects が self でない
static を弾くため、このカードは _is_plain から外れて Python
フォールバックになる）。

形:
- 第1条項: static {affects: {zone: bz, owner: opp,
  filter: {types: [creature]}}, if: {tapped: false},
  mod: {grant: [enters_tapped]}}。dmc52-007（第340弾）の「相手
  クリーチャーはタップされた状態で出る」static grant
  [enters_tapped] に if を付けた形。
- 第2条項: static {affects: {zone: bz, owner: you, other: true,
  filter: {types: [creature]}}, if: {tapped: true},
  mod: {power: 7000}}。other: true で自身を除く（_subject_match
  の other 分岐）。

テスト上の注意:
- setup の bz クリーチャーはターン1から攻撃できる（第600弾の
  _battle と同じ。ターン1の攻撃で T1631 をタップさせる）。
- 攻撃後の choose_breaker は最大ブレイク数を選ぶ（第146弾の形）。
  choose_shields は min 枚だけ選ぶ。
- 停止は T009 が相手 bz に入った時点で取る（次の自分のターン開始
  アンタップより前。タップ状態・パワー修整はその時点で読む）。
  支払いの組み合わせが1通りしかないと pay_mana 決定自体が出ず、
  召喚は advance の中で解決して次の自分のターン開始（アンタップ）
  まで進んでしまうため、タップ側のテストでは相手 bz に T005
  （スピードアタッカー）を置き、召喚直後の相手の攻撃決定で止める。
  回答直後の状態はタスク未解決のため、停止照合は advance 直後に
  行う（_drive は両方で見る）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1631 = {
    "id": "T1631", "name": "ブロック・キング型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 6, "power": 7000, "mana": 1,
    "races": ["ビートジョッキー", "スペシャルズ"],
    "keywords": ["double_breaker"],
    "text": ("W・ブレイカーこのクリーチャーがアンタップしていれば、相手の"
             "クリーチャーはタップしてバトルゾーンに出る。このクリーチャーが"
             "タップしていれば、自分の他のクリーチャーのパワーを+7000する。"),
    "abilities": [
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "opp",
                     "filter": {"types": ["creature"]}},
         "if": {"tapped": False},
         "mod": {"grant": ["enters_tapped"]}},
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "you", "other": True,
                     "filter": {"types": ["creature"]}},
         "if": {"tapped": True},
         "mod": {"power": 7000}},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _bz_cid(e, p, defn):
    return next(c for c in e.zlist("bz", p)
                if e.s.cards[c].defn == defn)


def _drive(e, plan, stop, limit=1200):
    """plan(d, keys) で決定に回答する汎用ドライバ（第339弾形）。
    stop(e) は advance の直後と回答の直後の両方で見る。支払いの
    組み合わせが1通りしかないと pay_mana 決定自体が出ず、召喚が
    answer の中で解決して次の自分のターン開始（アンタップ）まで
    進んでしまうため、回答直後の照合が要る。"""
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


def test_pilot687_parse():
    d = find(PROTO, "T1631")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1631
    parse_card(d, TABLES)


def test_pilot687_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1631)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot687_invalid_forms():
    bad = copy.deepcopy(FORM_T1631)
    bad["abilities"][0]["if"] = {"tapped": "yes"}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1631)
    bad2["abilities"][1]["if"] = {"tapped": 1}
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot687_untapped_opponent_enters_tapped(rules):
    """アンタップ時: 相手の T009 はタップして出る。自分の T001 の
    パワーは 2000 のまま（第2条項は働かない）。T1631 自身も 7000。"""
    e = setup(rules,
              {"bz": ["T1631", "T001"], "shield": ["T001"] * 5},
              {"hand": ["T009"], "mana": ["T009"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    state = {"played": False}

    def plan(d, keys):
        if d["kind"] == "main" and d.get("player") == 1 \
                and not state["played"] and "play:T009" in keys:
            e.answer([keys.index("play:T009")])
            state["played"] = True
            return
        _generic(d, keys, e)

    def stop(e):
        return any(e.s.cards[c].defn == "T009" for c in e.zlist("bz", 1))

    _drive(e, plan, stop)
    assert e.s.cards[_bz_cid(e, 1, "T009")].tapped is True
    assert e.chars_ro(_bz_cid(e, 0, "T001"))["power"] == 2000
    assert e.chars_ro(_bz_cid(e, 0, "T1631"))["power"] == 7000
    assert e.s.cards[_bz_cid(e, 0, "T1631")].tapped is False


def test_pilot687_tapped_opponent_enters_untapped_and_power_up(rules):
    """タップ時（ターン1に T1631 でプレイヤー攻撃）: 相手の T009 は
    アンタップで出る。自分の T001 のパワーは 9000。T1631 自身は
    7000 のまま（other: true で除外）。"""
    e = setup(rules,
              {"bz": ["T1631", "T001"], "shield": ["T001"] * 5},
              {"bz": ["T005"], "hand": ["T009"], "mana": ["T009"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    state = {"attacked": False, "played": False}

    def plan(d, keys):
        if d["kind"] == "attack" and d.get("player") == 0 \
                and not state["attacked"] \
                and "attack:T1631:player" in keys:
            e.answer([keys.index("attack:T1631:player")])
            state["attacked"] = True
            return
        if d["kind"] == "main" and d.get("player") == 1 \
                and not state["played"] and "play:T009" in keys:
            e.answer([keys.index("play:T009")])
            state["played"] = True
            return
        _generic(d, keys, e)

    def stop(e):
        return any(e.s.cards[c].defn == "T009" for c in e.zlist("bz", 1))

    _drive(e, plan, stop)
    assert e.s.cards[_bz_cid(e, 1, "T009")].tapped is False
    assert e.s.cards[_bz_cid(e, 0, "T1631")].tapped is True
    assert e.chars_ro(_bz_cid(e, 0, "T001"))["power"] == 9000
    assert e.chars_ro(_bz_cid(e, 0, "T1631"))["power"] == 7000
