"""語彙パイロット第588弾の実カード parse テスト（ラウンド622で登録）。

compare_cost_to_chosen 家族:
- dmex15-b031 だべべ村の大昆虫ギガマンティス /
  「虫虫大行進!!」: クリーチャー面は進化＋自分の自然の
  クリーチャーが破壊される時のマナ置換（partial
  構築済みの kind: replace）。呪文面は S・トリガー /
  相手のクリーチャーを１体選び、持ち主のマナゾーンに
  置く。そのクリーチャーよりコストが小さい
  ジャイアント・インセクトを１体、自分のマナゾーン
  から出す。コスト比較は cost_le に {sum:
  [{cost_of: chosen}, -1]} の式（第117弾 cost_lt_count）。
実挙動は踏み台の proto（T001 / T068 / T1010 /
T1507）で固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM = {
    "id": "dmex15-b031",
    "name": "だべべ村の大昆虫ギガマンティス /「虫虫大行進!!」",
    "faces": [
        {"name": "だべべ村の大昆虫ギガマンティス",
         "types": ["creature", "evolution"], "civs": ["nature"],
         "cost": 4, "power": 5000, "races": ["ジャイアント・インセクト"],
         "evolve_from": {"races": ["ジャイアント・インセクト"]},
         "abilities": [
             {"kind": "replace",
              "when": {"event": "move", "from": "bz", "to": "graveyard",
                       "reason": "destroy",
                       "subject": {"owner": "you",
                                   "filter": {"types": ["creature"],
                                              "civs": ["nature"]}}},
              "instead": [
                  {"op": "move", "select": {"ref": "event.subject"},
                   "to": "mana", "reason": "put"}]}]},
        {"name": "「虫虫大行進!!」",
         "types": ["spell"], "civs": ["nature"], "cost": 7,
         "keywords": ["s_trigger"],
         "spell": [
             {"op": "choose",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]}, "count": 1},
              "as": "chosen"},
             {"op": "move", "select": {"ref": "chosen"},
              "to": "mana", "reason": "put"},
             {"op": "choose",
              "select": {"zone": "mana", "owner": "you",
                         "filter": {"types": ["creature"],
                                    "races": ["ジャイアント・インセクト"],
                                    "cost_le": {"sum": [{"cost_of": "chosen"},
                                                         -1]}},
                         "count": 1},
              "as": "out"},
             {"op": "move", "select": {"ref": "out"},
              "to": "bz", "reason": "put"}]}],
    "mana": 1,
    "text": ("だべべ村の大昆虫ギガマンティス: 進化："
             "ジャイアント・インセクト１体の上に置く。 / 自分の"
             "自然のクリーチャーが破壊される時、墓地に置く"
             "かわりにマナゾーンに置く。 ／ 「虫虫大行進!!」: "
             "S・トリガー / 相手のクリーチャーを１体選び、"
             "持ち主のマナゾーンに置く。そのクリーチャーより"
             "コストが小さいジャイアント・インセクトを１体、"
             "自分のマナゾーンから出す。"),
}


def test_b031_registered_form():
    d = find(CONV, "dmex15-b031")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_b031_not_registered_anywhere_else():
    from tests._conv_cache import all_cards
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        p = CONV.parent / name
        ids = [c["id"] for c in all_cards(p)]
        assert "dmex15-b031" not in ids, name


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive(e, play_key, player=0, pick=None):
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1 - player and played:
            return
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == player and not played \
                and play_key in keys:
            e.answer([keys.index(play_key)])
            played = True
        elif pick is not None and any(pick in k for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if pick in k)])
        elif d["kind"] == "yes_no" and d["player"] == player:
            e.answer([keys.index("yes")] if "yes" in keys else [0])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def test_b031_spell_face_puts_smaller_insect():
    """実カード呪文面: 相手の T068（コスト3）を持ち主の
    マナに置き、T1010（コスト2）を自分のマナから出す。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dmex15-b031"],
               "mana": ["dmex15-b031", "T1010", "T001", "T001",
                        "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T068"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, "play:dmex15-b031:1")
    assert _defns(e, "mana", 1) == ["T068"]
    assert _defns(e, "bz", 1) == []
    assert _defns(e, "bz", 0) == ["T1010"]
    assert "T1010" not in _defns(e, "mana", 0)


def test_b031_no_put_when_not_smaller():
    """実カード対照: 対象 T001（コスト2）では T1010
    （コスト2）は出ない。"""
    rules = full_rules()
    e = setup(rules,
              {"hand": ["dmex15-b031"],
               "mana": ["dmex15-b031", "T1010", "T001", "T001",
                        "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, "play:dmex15-b031:1")
    assert _defns(e, "mana", 1) == ["T001"]
    assert _defns(e, "bz", 0) == []
    assert "T1010" in _defns(e, "mana", 0)


def test_b031_creature_face_replaces_destroy_with_mana():
    """実カードクリーチャー面: 自分の自然のクリーチャー
    T1010 が相手の T1507 で破壊される時、墓地ではなく
    自分のマナゾーンに置かれる。"""
    rules = full_rules()
    e = setup(rules,
              {"bz": ["dmex15-b031", "T1010"], "shield": ["T001"] * 5},
              {"hand": ["T1507"],
               "mana": ["T1507", "T1507", "T1507", "T1507"],
               "shield": ["T001"] * 5},
              filler="T142", deck_size=20)
    _drive(e, "play:T1507", player=1, pick="T1010")
    assert "T1010" in _defns(e, "mana", 0)
    assert "T1010" not in _defns(e, "graveyard", 0)
    assert "T1010" not in _defns(e, "bz", 0)
