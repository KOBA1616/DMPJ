"""第659弾 change_races_until_end_of_turn の実カードテスト。
dm08-017《レジェンド・アタッカー》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot659.py）とは別 invocation
で実行すること。登録形は提出形と一致（alias なし）。
実挙動は T1588 型と同形で、実カードで次を確認する。
- ドラゴノイド T764 はドラゴンになり +4000・W・ブレイカーを得て2枚ブレイクする
- ターン終了時に種族・パワー・ブレイク数が元に戻る
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

CARD = "dm08-017"

FORM_017 = {
    "id": CARD, "name": "レジェンド・アタッカー",
    "types": ["spell"], "civs": ["fire"],
    "cost": 4, "mana": 1,
    "text": ("このターンが終わるまで、バトルゾーンにある自分のドラゴノイドはすべてドラゴンに"
             "なり、パワーが+4000され、「W(ダブル)・ブレイカー」を得る。"),
    "spell": [
        {"op": "modify",
         "select": {"zone": "bz", "owner": "you",
                    "filter": {"races": ["ドラゴノイド"], "types": ["creature"]},
                    "count": "all"},
         "mod": {"races": ["ドラゴン"], "power": 4000, "grant": ["double_breaker"]},
         "duration": "end_of_turn"},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot659_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_017
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _bz_cid(e, p, defn):
    for c in e.zlist("bz", p):
        if e.s.cards[c].defn == defn:
            return c
    raise AssertionError(f"{defn} がバトルゾーンに無い: {[e.s.cards[c].defn for c in e.zlist('bz', p)]}")


def _run(rules, attack):
    """dm08-017 をターン1に唱える。attack なら T764 でプレイヤーへ攻撃して
    2枚ブレイクを確認し、そうでなければ相手ターンのはじめに効果の消滅を確認する。
    """
    e = setup(rules,
              {"bz": ["T764", "T001"], "hand": [CARD],
               "mana": ["T962"] * 4, "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    st = {"cast": False, "checked": False, "attacked": False,
          "breaker_opts": [], "shields_chosen": 0}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 0:
            if not st["cast"] and f"play:{CARD}" in keys:
                e.answer([keys.index(f"play:{CARD}")])
                st["cast"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 1 and not st["checked"]:
                assert st["cast"], "呪文が唱えられていない"
                ch = e.chars(_bz_cid(e, 0, "T764"))
                assert ch["races"] == ["ドラゴン"], ch["races"]
                assert ch["power"] == 6000, ch["power"]
                assert ch["breaks"] == 2, ch["breaks"]
                st["checked"] = True
            if attack and not st["attacked"] and "attack:T764:player" in keys:
                e.answer([keys.index("attack:T764:player")])
                st["attacked"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_breaker":
            st["breaker_opts"] = keys
            e.answer([keys.index("breaks:99")] if "breaks:99" in keys else [0])
        elif kind == "choose_shields":
            ans = list(range(d["min"]))
            st["shields_chosen"] += len(ans)
            e.answer(ans)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if attack and st["attacked"] and len(e.zlist("shield", 1)) == 3:
            return st
        if not attack and e.s.turn == 2 and kind == "charge" and d["player"] == 1:
            ch = e.chars(_bz_cid(e, 0, "T764"))
            assert ch["races"] == ["ドラゴノイド", "ビーストフォーク"], ch["races"]
            assert ch["power"] == 2000, ch["power"]
            assert ch["breaks"] == 1, ch["breaks"]
            return st
    raise AssertionError("照合に到達しなかった")


def test_pilot659_cards_double_break(rules):
    """実カード: ドラゴノイドはドラゴンになり +4000・W・ブレイカーで2枚ブレイクする。"""
    st = _run(rules, attack=True)
    assert st["cast"] and st["checked"] and st["attacked"]
    assert st["breaker_opts"] == []
    assert st["shields_chosen"] == 2


def test_pilot659_cards_effect_expires(rules):
    """実カード: ターン終了時に種族・パワー・ブレイク数が元に戻る。"""
    st = _run(rules, attack=False)
    assert st["cast"] and st["checked"]
