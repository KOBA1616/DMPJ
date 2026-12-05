"""第598弾の実カード parse テスト: dmrp02-026
ブブンド・タンク（name_summon、pure 1件）。

登録形の照合（source を除く完全一致）と、実カードでの
再確認（山札とマナから《ドドンブブ》を合計2体出す）。
proto 側の検証は test_vocab_pilot598.py。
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

TEXT = ("T・ブレイカー（このクリーチャーはシールドを"
        "３つブレイクする）このクリーチャーがバトルゾーンに"
        "出た時、自分の山札またはマナゾーンから"
        "《ドドンブブ》を合計２体まで選び、バトルゾーンに"
        "出す。その後、山札をシャッフルする。")

FORM = {
    "id": "dmrp02-026",
    "name": "ブブンド・タンク",
    "types": ["creature"], "civs": ["nature"], "cost": 8,
    "power": 13000, "races": ["グランセクト"],
    "mana": 1, "keywords": ["triple_breaker"],
    "text": TEXT,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": ["deck", "mana"], "owner": "you",
                         "look": True,
                         "filter": {"name": "ドドンブブ"},
                         "count": 2, "up_to": True},
              "as": "picks"},
             {"op": "move",
              "select": {"ref": "picks", "count": "all"},
              "to": "bz", "reason": "put"},
             {"op": "shuffle"},
         ]},
    ],
}


def test_dmrp02_026_form():
    d = find(CONV, "dmrp02-026")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_dmrp02_026_not_registered_elsewhere():
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        rows = (ROOT / "data" / "cards" / name).read_text()
        assert "dmrp02-026" not in rows


def test_dmrp02_026_puts_two_dodonbubu():
    """実カード: 山札1体＋マナ1体のドドンブブを両方
    バトルゾーンに出す。"""
    rules = full_rules()
    e = scenario.build(
        rules,
        {"p0": {"hand": ["dmrp02-026"],
                "mana": ["dmrp02-092"] + ["T001"] * 7,
                "deck": ["dmrp02-092"],
                "shield": ["T001"] * 5},
         "p1": {"shield": ["T001"] * 5},
         "filler": "T001", "seed": 1, "deck_size": 20})
    for _ in range(900):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 1:
            break
        if d["kind"] == "main" and d["player"] == 0 \
                and "play:dmrp02-026" in keys:
            e.answer([keys.index("play:dmrp02-026")])
        elif d["kind"] == "choose_cards" and d["player"] == 0:
            target = [i for i, o in enumerate(d["options"])
                      if o.get("cid") is not None
                      and e.s.cards[o["cid"]].defn == "dmrp02-092"]
            if target:
                e.answer(target)
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    else:
        raise AssertionError("相手の charge に到達しなかった")
    bz = [e.s.cards[c].defn for c in e.bz_tops(0)]
    assert bz.count("dmrp02-092") == 2
    assert "dmrp02-092" not in [e.s.cards[c].defn
                                for c in e.zlist("mana", 0)]
