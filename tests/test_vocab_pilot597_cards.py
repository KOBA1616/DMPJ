"""第597弾の実カード parse テスト: dmx19-s45
邪帝類強欲目 カリグラーティ（distinct_civ_count、pure 1件）。

登録形の照合（source を除く完全一致）と、実カードでの
再確認（5文明マナでワールド・ブレイカーを得て全ブレイク。
ブレイカーが複数ある時は 509.2c の choose_breaker で
breaks:99 を選ぶ）。proto 側の検証は
test_vocab_pilot597.py。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402

TABLES = load_tables()
ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"

TEXT = ("このクリーチャーをバトルゾーンに出した時、自分の"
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

FORM = {
    "id": "dmx19-s45",
    "name": "邪帝類強欲目 カリグラーティ",
    "types": ["creature"], "civs": ["nature"], "cost": 9,
    "power": 14000, "races": ["ジュラシック・コマンド・ドラゴン"],
    "mana": 1, "keywords": ["triple_breaker"],
    "text": TEXT,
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
}


def test_dmx19_s45_form():
    d = find(CONV, "dmx19-s45")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_dmx19_s45_not_registered_elsewhere():
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        rows = (ROOT / "data" / "cards" / name).read_text()
        assert "dmx19-s45" not in rows


def test_dmx19_s45_world_breaker():
    """実カード: 5文明のマナから召喚するとパワー24000に
    なり、次のターンの攻撃で choose_breaker で
    ワールド・ブレイカーを選んで全ブレイクする。"""
    rules = full_rules()
    mana = ["T001", "T004", "T005", "T008", "T009"] + ["T001"] * 4
    e = scenario.build(
        rules,
        {"p0": {"hand": ["dmx19-s45"], "mana": mana,
                "shield": ["T001"] * 5},
         "p1": {"shield": ["T001"] * 5},
         "filler": "T001", "seed": 1, "deck_size": 30})
    p0_charges = 0
    attacked = False
    for _ in range(1200):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 0:
            p0_charges += 1
            if p0_charges >= 3:
                break
        if d["kind"] == "main" and d["player"] == 0 \
                and "play:dmx19-s45" in keys:
            e.answer([keys.index("play:dmx19-s45")])
        elif d["kind"] == "attack" and d["player"] == 0 \
                and not attacked \
                and "attack:dmx19-s45:player" in keys:
            e.answer([keys.index("attack:dmx19-s45:player")])
            attacked = True
        elif d["kind"] == "choose_breaker":
            pick = next((i for i, k in enumerate(keys)
                         if k == "breaks:99"), 0)
            e.answer([pick])
        elif d["kind"] == "yes_no" and d["player"] == 0:
            e.answer([keys.index("yes")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    else:
        raise AssertionError("p0 のターン3の charge に到達しなかった")
    assert attacked
    cid = next(c for c in e.bz_tops(0)
               if e.s.cards[c].defn == "dmx19-s45")
    assert e.chars(cid)["power"] == 24000
    assert len(e.zlist("shield", 1)) == 0
