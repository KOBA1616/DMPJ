"""語彙パイロット第597弾: distinct_civ_count
（自分のマナゾーンにある文明ひとつにつき〜、pure 1件）。

新規語彙なし。3条項とも確立済みの部品で表せる（本カードは
過去に「3条項の複合」として見送られたが、文明数そのものが
数えられないという判断ではなかった）:
- 「文明ひとつにつき1枚引いてもよい」は may [draw
  {count: {civ_count: {zone: mana, owner: you}}}]。
  civ_count は文明の種類数を数える式（第79弾。
  selectors の確立形で多色は各文明を数える）。draw の
  count に式を渡す形は var/sum の先例がある。
- 「文明ひとつにつきパワー+2000」は static
  {mod: {power: {amount: 2000, count: {civ_count: ...}}}}
  （dm23bd5-029 遊戯の超人と同形）。
- 「すべての文明があればワールド・ブレイカーを得る」は
  文明ごとの count >= 1 を all で結ぶ if＋grant
  （dmex06-043 一面 エニク＝アークと同形。civ_count >= 5
  でなく文明別に数えるのは、無色のみのマナで種類数が
  増える端ケースを避けるため同先例に従う）。
- T1517 カリグラーティ型: dmx19-s45 と同形。
マナ役: T001（自然）/ T004（光）/ T005（火）/ T008（闇）/
T009（水）（第392弾の判別役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1517 = ("このクリーチャーをバトルゾーンに出した時、自分の"
             "マナゾーンにある文明ひとつにつき１枚、カードを"
             "引いてもよい。自分のマナゾーンにある文明ひとつに"
             "つき、このクリーチャーのパワーは+2000される。"
             "T・ブレイカー自分のマナゾーンにすべての文明が"
             "あれば、このクリーチャーは「ワールド・ブレイカー」を"
             "得る。（「ワールド・ブレイカー」を得たクリーチャーは"
             "相手のシールドをすべてブレイクする）")


def _civ_ge(civ):
    return {"cmp": [{"count": {"zone": "mana", "owner": "you",
                               "filter": {"civs": [civ]}}},
                    ">=", 1]}


_CIV_COUNT = {"civ_count": {"zone": "mana", "owner": "you"}}

FORM_1517 = {
    "id": "T1517",
    "name": "T1517 カリグラーティ型",
    "types": ["creature"], "civs": ["nature"], "cost": 9,
    "power": 14000, "races": ["ジュラシック・コマンド・ドラゴン"],
    "keywords": ["triple_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "may", "body": [
             {"op": "draw", "count": _CIV_COUNT}]}]},
        {"kind": "static", "affects": "self",
         "mod": {"power": {"amount": 2000, "count": _CIV_COUNT}}},
        {"kind": "static", "affects": "self",
         "if": {"all": [_civ_ge(c) for c in
                        ("light", "water", "darkness", "fire",
                         "nature")]},
         "mod": {"grant": ["world_breaker"]}},
    ],
    "mana": 1,
    "text": TEXT_1517,
}

MANA_4CIV = ["T001", "T004", "T005", "T009"] + ["T001"] * 5
MANA_5CIV = ["T001", "T004", "T005", "T008", "T009"] + ["T001"] * 4


def test_pilot597_parse_and_skeleton():
    d = find(PROTO, "T1517")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1517
    parse_card(d, TABLES)


def _summon(e):
    """p0 のターン1に T1517 を召喚し、CIP の may には
    yes と答え、相手の charge 決定まで進める。
    召喚直前の手札枚数を返す。"""
    hand_before = None
    for _ in range(900):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 1:
            return hand_before
        if d["kind"] == "main" and d["player"] == 0 \
                and "play:T1517" in keys:
            hand_before = len(e.zlist("hand", 0))
            e.answer([keys.index("play:T1517")])
        elif d["kind"] == "yes_no" and d["player"] == 0:
            e.answer([keys.index("yes")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def _my_cid(e):
    return next(c for c in e.bz_tops(0)
                if e.s.cards[c].defn == "T1517")


def test_pilot597_draw_and_power_four_civs(rules):
    """マナの文明が4種なら CIP で4枚引き、パワーは
    14000＋2000×4＝22000。"""
    e = setup(rules,
              {"hand": ["T1517"], "mana": MANA_4CIV,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=30)
    hand_before = _summon(e)
    assert hand_before is not None
    assert len(e.zlist("hand", 0)) == hand_before - 1 + 4
    assert e.chars(_my_cid(e))["power"] == 22000


def _attack_player(e):
    """p0 のターン2の攻撃決定で T1517 がプレイヤーを
    攻撃し、ブレイクが解決して p0 のターン3の charge
    まで進める。"""
    p0_charges = 0
    attacked = False
    for _ in range(900):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 0:
            p0_charges += 1
            if p0_charges >= 2:
                return attacked
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked \
                and "attack:T1517:player" in keys:
            e.answer([keys.index("attack:T1517:player")])
            attacked = True
        elif d["kind"] == "choose_breaker":
            # 509.2c: 複数のブレイカー能力を持つ時は使う能力を
            # 選ぶ。ワールド・ブレイカー（breaks:99）があれば
            # それを、なければ先頭を選ぶ
            pick = next((i for i, k in enumerate(keys)
                         if k == "breaks:99"), 0)
            e.answer([pick])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "yes_no" and d["player"] == 0:
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("p0 のターン3の charge に到達しなかった")


def test_pilot597_world_breaker_with_all_civs(rules):
    """マナにすべての文明（5種）があればワールド・
    ブレイカーを得て、攻撃で相手のシールドをすべて
    ブレイクする。パワーは 14000＋2000×5＝24000。"""
    e = setup(rules,
              {"hand": ["T1517"], "mana": MANA_5CIV,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=30)
    _summon(e)
    assert e.chars(_my_cid(e))["power"] == 24000
    assert _attack_player(e)
    assert len(e.zlist("shield", 1)) == 0


def test_pilot597_triple_breaker_without_all_civs(rules):
    """対照: 文明が4種ではワールド・ブレイカーを得ず、
    T・ブレイカーの3枚だけブレイクする。"""
    e = setup(rules,
              {"hand": ["T1517"], "mana": MANA_4CIV,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=30)
    _summon(e)
    assert _attack_player(e)
    assert len(e.zlist("shield", 1)) == 2
