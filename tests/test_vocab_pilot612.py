"""語彙パイロット第612弾: destroy_fallback
（破壊する。それができなければ〜、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 「それができなければ」の分岐は、行為を as で束縛し
  if {not: {exists: {ref: ...}}} で受けるイディオム
  （dm24sd1-007《クミタテ・チュリス》の discard 版が
  先例。destroy の as 束縛は dmr15-s03《アスモシス》
  の登録形が先例で、束縛は実際に移動したカードを
  指す）。
- mill はマクロ {op: mill, owner: opp, count: 5}
  （山札の上から5枚を墓地へ）。
- ムゲンクライムは面の宣言 mugen_climb
  {tap, cost, civs}（第22弾以降の確立形。本弾では
  parse 対象に含めるだけ）。
- T1532 ベゴマ型: dmrp15-s03 と同形。
踏み台: T1263（パワー7000のバニラ。破壊対象）、
T001（相手の山札のフィラー。ミルの観測に使う）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1532 = (
    "ムゲンクライム ３（自分のクリーチャーを３体"
    "タップし、 [dd03]支払って、このクリーチャーを"
    "自分の手札または墓地から召喚してもよい）"
    "W・ブレイカーこのクリーチャーが攻撃する時、"
    "相手のクリーチャーを１体破壊する。それが"
    "できなければ、相手は自身の山札の上から５枚を"
    "墓地に置く。")

FORM_1532 = {
    "id": "T1532", "name": "T1532 ベゴマ型",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 5, "power": 7000,
    "races": ["デーモン・コマンド", "チーム零"],
    "mana": 1,
    "mugen_climb": {"tap": 3, "cost": 3,
                    "civs": ["darkness"]},
    "keywords": ["double_breaker"],
    "text": TEXT_1532,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]},
                         "count": 1},
              "as": "d"},
             {"op": "if",
              "cond": {"not": {"exists": {"ref": "d"}}},
              "then": [{"op": "mill", "owner": "opp",
                        "count": 5}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot612_parse_and_skeleton():
    d = find(PROTO, "T1532")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1532
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _attack_player(e, pick_defn=None, max_steps=400):
    """T1532 でプレイヤーを攻撃し、破壊対象の選択では
    pick_defn を選び、相手の charge 決定まで進める。"""
    attacked = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if attacked and d["kind"] == "charge" and d["player"] == 1:
            return
        if not attacked and d["kind"] == "attack" \
                and d["player"] == 0:
            key = "attack:T1532:player"
            assert key in keys, keys
            e.answer([keys.index(key)])
            attacked = True
        elif d["kind"] == "choose_cards":
            idx = next((i for i, o in enumerate(d["options"])
                        if o.get("cid") is not None
                        and e.s.cards[o["cid"]].defn == pick_defn),
                       0)
            e.answer([idx])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_pilot612_destroy_when_target_exists(rules):
    """相手のクリーチャーがいれば選んで破壊し、
    ミルは起きない（相手の墓地は破壊した1体だけ）。"""
    e = setup(rules,
              {"bz": ["T1532"], "shield": ["T001"] * 5},
              {"bz": ["T001", "T1263"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _attack_player(e, pick_defn="T1263")
    assert _defns(e, "graveyard", 1) == ["T1263"]
    assert _defns(e, "bz", 1) == ["T001"]


def test_pilot612_mill_when_no_target(rules):
    """相手のクリーチャーがいなければ破壊できず、
    かわりに相手の山札の上から5枚が墓地に置かれる。"""
    e = setup(rules,
              {"bz": ["T1532"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    deck_before = len(e.zlist("deck", 1))
    _attack_player(e)
    assert _defns(e, "graveyard", 1) == ["T001"] * 5
    # 山札の減少は ミル5枚＋相手ターン開始のドロー1枚
    assert len(e.zlist("deck", 1)) == deck_before - 6
