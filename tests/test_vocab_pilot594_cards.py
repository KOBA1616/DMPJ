"""語彙パイロット第594弾の実カード parse テスト（ラウンド628で登録）。

bakushin_double 家族:
- dm32-016 爆進レーザー・ネット: 光のコスト４呪文。
  次のうちいずれかひとつを選ぶ（自分のクリーチャーを
  ２体まで選んでこのターン、ブロックされない／この
  ターンの終わりに、自分のクリーチャーを２体まで
  選んでアンタップする）。爆進ダブル（自分の進化
  クリーチャーがあれば両方選んでもよい）は
  if＋modal の型（dm25ex3-tf08 の先例）で表した。
実挙動は踏み台の proto（T339 / T001 / T068 /
T017 / T004）で固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

_MODE1 = {"op": "modify",
          "select": {"zone": "bz", "owner": "you",
                     "filter": {"types": ["creature"]},
                     "count": 2, "up_to": True},
          "mod": {"grant": ["unblockable"]},
          "duration": "end_of_turn"}
_MODE2 = {"op": "delayed_trigger",
          "when": {"event": "turn_end"},
          "effect": [
              {"op": "untap",
               "select": {"zone": "bz", "owner": "you",
                          "filter": {"types": ["creature"]},
                          "count": 2, "up_to": True}}]}

FORM = {
    "id": "dm32-016", "name": "爆進レーザー・ネット",
    "types": ["spell"], "civs": ["light"], "cost": 4,
    "mana": 1,
    "text": ("次のうちいずれかひとつを選ぶ。\n"
             "バトルゾーンにある自分のクリーチャーを２体まで選ぶ。"
             "このターン、そのクリーチャーはブロックされない。\n"
             "このターンの終わりに、バトルゾーンにある自分の"
             "クリーチャーを２体まで選んでアンタップする。\n"
             "爆進ダブル(バトルゾーンに自分の進化クリーチャーが"
             "あれば、この効果を両方とも選んでもよい)"),
    "spell": [
        {"op": "if",
         "cond": {"exists": {"zone": "bz", "owner": "you",
                             "filter": {"types": ["creature"],
                                        "evolution": True}}},
         "then": [_MODE1, _MODE2],
         "else": [{"op": "modal", "modes": [[_MODE1], [_MODE2]]}]}],
}


def test_016_registered_form():
    d = find(CONV, "dm32-016")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_016_not_registered_anywhere_else():
    from tests._conv_cache import all_cards
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        p = CONV.parent / name
        ids = [c["id"] for c in all_cards(p)]
        assert "dm32-016" not in ids, name


def _tapped(e, p):
    return {e.s.cards[c].defn: e.s.cards[c].tapped
            for c in e.zlist("bz", p)
            if e.s.cards[c].controller == p}


def _pick_bz(e, d, defns):
    idx = [i for i, o in enumerate(d["options"])
           if o.get("cid") is not None
           and e.s.cards[o["cid"]].controller == 0
           and e.s.cards[o["cid"]].zone == "bz"
           and e.s.cards[o["cid"]].defn in defns]
    assert idx, [o["key"] for o in d["options"]]
    e.answer(idx)


def test_016_mode1_grants_unblockable():
    """実カード: モード１で選んだ T001 だけがブロック
    されない（相手ブロッカーがいてもブロック決定が
    出ない）。選ばなかった T068 は通常どおり。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm32-016"], "mana": ["T339"] * 4,
               "bz": ["T001", "T068"], "shield": ["T001"] * 5},
              {"bz": ["T004"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = granted = False
    attacker = None
    blocked = {}
    for _ in range(800):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played \
                and "play:dm32-016" in keys:
            e.answer([keys.index("play:dm32-016")])
            played = True
        elif d["kind"] == "choose_mode" and d["player"] == 0:
            e.answer([0])
        elif d["kind"] == "choose_cards" and d["player"] == 0 \
                and played and not granted:
            _pick_bz(e, d, {"T001"})
            granted = True
        elif d["kind"] == "attack" and d["player"] == 0:
            todo = [k for k in keys if k.startswith("attack:")
                    and k.endswith(":player")]
            if todo:
                attacker = todo[0].split(":")[1]
                e.answer([keys.index(todo[0])])
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "block":
            blocked[attacker] = True
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    else:
        raise AssertionError("相手の charge に到達しなかった")
    assert played and granted
    assert blocked.get("T001") is not True
    assert blocked.get("T068") is True
    assert len(e.zlist("shield", 1)) == 3


def test_016_bakushin_both_with_evolution():
    """実カード: 自分の進化クリーチャー（T017）があれば
    両方の効果が働き、攻撃した２体はターンの終わりに
    アンタップする。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dm32-016"], "mana": ["T339"] * 4,
               "bz": ["T017", "T001"], "shield": ["T001"] * 5},
              {"bz": ["T004"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = granted = untapped = False
    saw_mode = False
    for _ in range(800):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played \
                and "play:dm32-016" in keys:
            e.answer([keys.index("play:dm32-016")])
            played = True
        elif d["kind"] == "choose_mode":
            saw_mode = True
            e.answer([0])
        elif d["kind"] == "choose_cards" and d["player"] == 0 \
                and played and not granted:
            _pick_bz(e, d, {"T017", "T001"})
            granted = True
        elif d["kind"] == "choose_cards" and d["player"] == 0 \
                and granted:
            _pick_bz(e, d, {"T017", "T001"})
            untapped = True
        elif d["kind"] == "attack" and d["player"] == 0:
            todo = [k for k in keys if k.startswith("attack:")
                    and k.endswith(":player")]
            if todo:
                e.answer([keys.index(todo[0])])
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    else:
        raise AssertionError("相手の charge に到達しなかった")
    assert played and granted and untapped
    assert saw_mode is False
    assert _tapped(e, 0) == {"T017": False, "T001": False}
    # T017 は W・ブレイカー（2枚）＋T001（1枚）で５→２
    assert len(e.zlist("shield", 1)) == 2
