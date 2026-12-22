# -*- coding: utf-8 -*-
"""第664弾の実カードテスト: dm10-016《バトル・コロシアム》（tap_all_except_chosen）。

実カードでプロト T1594 と同じ挙動（各プレイヤーが1体ずつ残し、他をすべて
タップする）になることを確かめる。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules, all_cards  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_016 = {
    "id": "dm10-016", "name": "バトル・コロシアム",
    "types": ["spell"], "civs": ["light"],
    "cost": 2, "mana": 1,
    "text": ("各プレイヤーは、バトルゾーンにある自分自身のクリーチャーを１体ずつ選ぶ。"
             "その後、バトルゾーンにあるその他のクリーチャーをすべてタップする。"),
    "spell": [
        {"op": "choose",
         "select": {"zone": "bz", "owner": "you",
                    "filter": {"types": ["creature"]}, "count": 1},
         "as": "keep_you"},
        {"op": "choose",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]}, "count": 1,
                    "chooser": "opp"},
         "as": "keep_opp"},
        {"op": "tap",
         "select": {"zone": "bz", "owner": "any",
                    "filter": {"types": ["creature"]}, "count": "all",
                    "exclude": [{"ref": "keep_you"}, {"ref": "keep_opp"}]}},
    ],
}

GUARDIAN = "dm10-016"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _tapped(e, zone, p):
    # bz は共有ゾーンのため zlist("bz", p) は両プレイヤー分を返す。
    # プレイヤー別の bz トップは bz_tops(p) で取る（第660弾の教訓）。
    return {e.s.cards[c].defn: bool(e.s.cards[c].tapped)
            for c in e.bz_tops(p)}


def _run(rules, p1_bz):
    """ターン1に dm10-016 を唱える。自分は T004 を残し、相手は T015 を残す。
    照合点は自分のターン1の攻撃決定（唱えた直後）。"""
    e = setup(rules,
              {"hand": [GUARDIAN], "mana": ["T004", "T015"],
               "bz": ["T004", "T015"], "shield": ["T001"] * 5},
              {"bz": list(p1_bz), "mana": ["T001"] * 5, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    st = {"cast": False, "kept_you": False, "kept_opp": False,
          "checked": False}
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
            if not st["cast"] and f"play:{GUARDIAN}" in keys:
                e.answer([keys.index(f"play:{GUARDIAN}")])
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
        elif kind == "choose_cards" and d["player"] == 0:
            hit = [i for i, k in enumerate(keys) if "T004" in k]
            assert hit, f"自分の T004 が選択肢に無い: {keys}"
            e.answer([hit[0]])
            st["kept_you"] = True
        elif kind == "choose_cards" and d["player"] == 1:
            hit = [i for i, k in enumerate(keys) if "T015" in k]
            assert hit, f"相手の T015 が選択肢に無い: {keys}"
            e.answer([hit[0]])
            st["kept_opp"] = True
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 1 and st["cast"] and not st["checked"]:
                mine = _tapped(e, "bz", 0)
                assert mine == {"T004": False, "T015": True}, mine
                theirs = _tapped(e, "bz", 1)
                if p1_bz:
                    assert theirs == {"T004": True, "T015": False}, theirs
                    assert st["kept_opp"], "相手の選択が起きていない"
                else:
                    assert theirs == {}, theirs
                assert st["kept_you"], "自分の選択が起きていない"
                st["checked"] = True
            if "pass" in keys:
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
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif kind == "choose_breaker":
            e.answer([keys.index("breaks:99")] if "breaks:99" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if st["checked"]:
            return st
    raise AssertionError("照合に到達しなかった")


def test_pilot664_cards_parse():
    from dmsim.cards import cardstore
    import pathlib
    cards = all_cards(pathlib.Path("data/cards/converted.yaml"))  # 読み直し回避: _conv_cache
    d = next(c for c in cards if c["id"] == "dm10-016")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_016
    parse_card(d, TABLES)


def test_pilot664_cards_keep_one_each_side_taps_rest(rules):
    """両陣営2体ずつ: 選んだ1体ずつが残り、他の3体がタップされる。"""
    st = _run(rules, ["T004", "T015"])
    assert st["cast"] and st["kept_you"] and st["kept_opp"] and st["checked"]


def test_pilot664_cards_empty_opponent_side_still_taps_rest(rules):
    """相手の場が空: 相手の choose は決定を出さず、自分の非選択だけタップされる。"""
    st = _run(rules, [])
    assert st["cast"] and st["kept_you"] and not st["kept_opp"] and st["checked"]
