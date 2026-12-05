# -*- coding: utf-8 -*-
"""第698弾: indestructible_while_blocking（dmrp22-029 大青守星 イマムーソー型）

対象: T1677 大青守星 イマムーソー型（光、コスト5、パワー4000、
メタリカ/レクスターズ、G・ストライク/ブロッカー）。
- 第2文「自分のタマシードがあれば、このクリーチャーの召喚コストを２少なくする」:
  partial の static は誤記録（affects の filter に race_has: "タマシードが
  あればこの"）。dmrp21-066 の確立形に正す:
  static {zone: hand, affects: self, if: {exists: {zone: bz, owner: you,
  filter: {types: [tamaseed]}}}, mod: {cost: -2}}。
- 第4文「ブロック中、このクリーチャーは破壊されない」: 新語彙
  battle_indestructible {when: blocking}。static {affects: self,
  mod: {battle_indestructible: {when: blocking}}}。ブロック状態は進行中の
  攻撃タスク（blocked かつ target がこのカード）で判定する（combat.py
  _battle_indestructible、power_when の blocking 判定と同型）。
  エンジン変更: defs.py 検証＋schema.py＋card.schema.json 再生成＋
  core.py _chars_calc（新 chars 欄 battle_indestructible_blocking）＋
  combat.py＋rustcore.py（_self_mods の可否判定＋_self_battle）＋
  Rust rules.rs（Def 欄）＋engine.rs（battle_indestructible＋chars_json）。
  cargo check 通過。maturin 再ビルド＋wheel 再インストール済み。
  Rust スタンプは再記録しない（第654弾と同一の扱い）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

COST_STATIC = {
    "kind": "static",
    "zone": "hand",
    "affects": "self",
    "if": {"exists": {"zone": "bz", "owner": "you",
                      "filter": {"types": ["tamaseed"]}}},
    "mod": {"cost": -2},
}

BLOCK_STATIC = {
    "kind": "static",
    "affects": "self",
    "mod": {"battle_indestructible": {"when": "blocking"}},
}

FORM_T1677 = {
    "id": "T1677", "name": "大青守星 イマムーソー型",
    "types": ["creature"], "civs": ["light"],
    "cost": 5, "power": 4000, "mana": 1,
    "races": ["メタリカ", "レクスターズ"],
    "keywords": ["g_strike", "blocker"],
    "abilities": [copy.deepcopy(COST_STATIC),
                  copy.deepcopy(BLOCK_STATIC)],
    "text": ("{GS} G・ストライク（このクリーチャーを自分のシールドゾーンから"
             "手札に加える時、相手に見せ、相手のクリーチャーを１体選んでもよい。"
             "このターン、そのクリーチャーは攻撃できない）\n"
             "自分のタマシードがあれば、このクリーチャーの召喚コストを２少なくする。\n"
             "ブロッカー（このクリーチャーをタップして、相手クリーチャーの攻撃先を"
             "このクリーチャーに変更してもよい）\n"
             "ブロック中、このクリーチャーは破壊されない。"),
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _defns(e, zone, player=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _bz_defns(e, player):
    return [e.s.cards[c].defn for c in e.bz_tops(player)]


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
        e.answer(list(range(d["min"])))


def test_pilot698_parse():
    d = find(PROTO, "T1677")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1677
    parse_card(d, TABLES)


def test_pilot698_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1677)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot698_invalid_forms():
    bad = copy.deepcopy(FORM_T1677)
    bad["abilities"][1]["mod"]["battle_indestructible"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1677)
    bad2["abilities"][1]["mod"]["battle_indestructible"] = {"when": "attacking"}
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)
    bad3 = copy.deepcopy(FORM_T1677)
    bad3["abilities"][1]["mod"]["battle_indestructible"] = {"when": "blocking", "opponent_filter": {"types": ["creature"]}}
    with pytest.raises(DefError):
        parse_card(bad3, TABLES)


def test_pilot698_cost_reduced_with_tamaseed(rules):
    """タマシードが場にあれば pay_cost 5→3、無ければ 5 のまま。"""
    for with_seed, want in ((True, 3), (False, 5)):
        bz = ["T1678"] if with_seed else []
        e = setup(rules,
                  {"hand": ["T1677"], "mana": ["T1680"] * 5,
                   "bz": bz, "shield": ["T001"] * 5},
                  {"shield": ["T001"] * 5},
                  filler="T001", deck_size=20)
        cid = next(c for c in e.zlist("hand", 0)
                   if e.s.cards[c].defn == "T1677")
        assert e.chars_ro(cid)["pay_cost"] == want
        assert e.chars_ro(cid)["cost"] == 5


def _run_battle(rules, block, max_steps=200):
    """T1677（パワー4000）が T1679（パワー5000）とバトルする。

    block=True: 相手の攻撃を T1677 でブロックする（ブロック中の破壊耐性が付く）。
    block=False: ブロックせず盾を割らせ、翌ターン T1677 でタップ状態の T1679
    を攻撃する（攻撃側なので耐性は付かない）。
    戻り値: バトル解決直後の engine。
    """
    e = setup(rules,
              {"bz": ["T1677"], "shield": ["T001"] * 5},
              {"bz": ["T1679"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        # ブロック側のバトル解決: 相手のターンが終わり自分の次のターンの
        # charge が来たら止める（T1679 は攻撃でタップ済み）。
        if block and kind == "charge" and d.get("player") == 0:
            t1679 = [c for c in e.bz_tops(1)
                     if e.s.cards[c].defn == "T1679"]
            if t1679 and e.s.cards[t1679[0]].tapped:
                return e
        if kind == "charge" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "main" and "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "attack" and d.get("player") == 1 \
                and "attack:T1679:player" in keys:
            e.answer([keys.index("attack:T1679:player")])
        elif kind == "block" and d.get("player") == 0:
            if block:
                tgt = [k for k in keys if "T1677" in k]
                assert tgt, f"ブロックの選択肢に T1677 が無い: {keys}"
                e.answer([keys.index(tgt[0])])
            else:
                e.answer([keys.index("no_block")])
        elif kind == "attack" and d.get("player") == 0 and not block \
                and "attack:T1677:T1679" in keys:
            e.answer([keys.index("attack:T1677:T1679")])
            # 攻撃側のバトル解決まで進める: 次の決定が出るまで回す
            d2 = e.advance()
            assert d2 is not None, "決定が尽きた"
            return e
        elif kind == "attack" and "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            _generic(d, keys, e)
    raise AssertionError("バトルの解決に到達しなかった")


def test_pilot698_blocking_survives(rules):
    """ブロック中はパワーで負けても破壊されない。T1677 も T1679 も場に残る。"""
    e = _run_battle(rules, True)
    assert "T1677" in _bz_defns(e, 0)
    assert "T1679" in _bz_defns(e, 1)


def test_pilot698_attacking_is_destroyed(rules):
    """攻撃側（ブロック中ではない）のバトルではパワー負けで破壊される。"""
    e = _run_battle(rules, False)
    assert "T1677" not in _bz_defns(e, 0)
    assert "T1677" in _defns(e, "graveyard", 0)
    assert "T1679" in _bz_defns(e, 1)
