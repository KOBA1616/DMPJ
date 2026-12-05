"""第646弾 destroy_replaces_to_mana の実カードテスト。
dmex08-021《鎧亜の咆哮キリュー・ジルヴェス》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot646.py）とは別 invocation
で実行すること。登録形は提出形と一致（source.aliases に同名
別刷り5件を畳み込み）。

実挙動は T1571 型と同形で、実カードで次を確認する。
- 出た時、全自クリーチャーが speed_attacker＋slayer を得る
  （出たターンの攻撃が可能）
- 同ターン、T001 がタップされた T143 を攻撃して負けると墓地
  へ行かずマナへ行き、スレイヤーで T143 が墓地へ行く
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

CARD = "dmex08-021"

TEXT_CARD = ("このクリーチャーがバトルゾーンに出た時、そのターン、"
             "自分のクリーチャーすべてに「スピードアタッカー」と"
             "「スレイヤー」を与える。そのターン中、それらのクリー"
             "チャーが破壊される時、墓地に置くかわりに自分のマナ"
             "ゾーンに置く。")

FORM_CARD = {
    "id": CARD, "name": "鎧亜の咆哮キリュー・ジルヴェス",
    "types": ["creature"], "civs": ["darkness", "fire", "nature"],
    "cost": 5, "power": 1000, "races": ["ロスト・クルセイダー"],
    "mana": 1, "text": TEXT_CARD,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify",
              "select": {"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]},
                         "count": "all"},
              "mod": {
                  "grant": ["speed_attacker", "slayer"],
                  "gain": [
                      {"kind": "replace",
                       "when": {"event": "move", "to": "graveyard",
                                "reason": "destroy", "subject": "self"},
                       "instead": [
                           {"op": "move", "select": {"ref": "self"},
                            "to": "mana", "reason": "put"},
                       ]},
                  ],
              },
              "duration": "end_of_turn"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot646_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_CARD
    assert d["source"].get("aliases") == [
        "dm25-035", "dmbd01-014", "dmc61-059", "dmx08-024",
        "dmx22b-108"]
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    if zone == "bz":
        return any(e.s.cards[c].defn == defn
                   and e.s.cards[c].owner == player
                   for c in e.zlist(zone, player))
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _defns(e, zone, p):
    if zone == "bz":
        return [e.s.cards[c].defn for c in e.zlist(zone, p)
                if e.s.cards[c].owner == p]
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def test_pilot646_cards_grant_slayer_and_replace_to_mana(rules):
    """実カード: 出た時、全自クリーチャーが speed_attacker＋
    slayer を得る。T001 がタップされた T143 を攻撃して負けると
    マナへ行き、スレイヤーで T143 が墓地へ行く。"""
    e = setup(rules,
              {"hand": [CARD],
               "mana": ["T053", "T053", "T143", "T143", "T002"],
               "bz": ["T001"], "shield": ["T001"] * 5},
              {"bz": ["T143"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    e.s.cards[_bz_cid(e, 1, "T143")].tapped = True
    played = False
    checked_grant = False
    attacked_card = False
    attacked_t001 = False
    for _ in range(600):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d["player"] == 0 and e.s.turn == 1 \
                and not checked_grant:
            for defn in ("T001", CARD):
                kws = e.chars_ro(_bz_cid(e, 0, defn))["keywords"]
                assert "speed_attacker" in kws, (defn, kws)
                assert "slayer" in kws, (defn, kws)
            checked_grant = True
        if kind == "main" and d["player"] == 0:
            if f"play:{CARD}" in keys:
                e.answer([keys.index(f"play:{CARD}")])
                played = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 1 and "attack:T001:T143" in keys \
                    and not attacked_t001:
                e.answer([keys.index("attack:T001:T143")])
                attacked_t001 = True
            elif e.s.turn == 1 and f"attack:{CARD}:player" in keys \
                    and not attacked_card:
                e.answer([keys.index(f"attack:{CARD}:player")])
                attacked_card = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_replacement":
            e.answer([0])
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if _in_zone(e, "mana", 0, "T001") \
                and _in_zone(e, "graveyard", 1, "T143"):
            break
    assert played
    assert checked_grant
    assert attacked_card and attacked_t001
    assert _in_zone(e, "mana", 0, "T001"), _defns(e, "mana", 0)
    assert not _in_zone(e, "graveyard", 0, "T001")
    assert _in_zone(e, "graveyard", 1, "T143"), _defns(e, "graveyard", 1)
    assert not _in_zone(e, "bz", 1, "T143")
    assert _in_zone(e, "bz", 0, CARD)
