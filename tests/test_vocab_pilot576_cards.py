"""語彙パイロット第576弾の実カード parse テスト（ラウンド610で登録）。

untap_trigger 家族:
- dmr02-s01 聖霊王ガガ・ラスト・ミステリカ: 進化、T・ブレイカー。
  アンタップされた時、山札を一番下の２枚を残してすべて引く。
  その後、S・トリガー付き呪文を好きな枚数コストを支払わずに
  唱え、S・トリガー付きクリーチャーを好きな数コストを
  支払わずに召喚してもよい。
実挙動は踏み台の proto（T1496 / T207 / T001）で固定する。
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
    "id": "dmr02-s01", "name": "聖霊王ガガ・ラスト・ミステリカ",
    "types": ["creature", "evolution"], "civs": ["light"],
    "cost": 9, "power": 13000,
    "races": ["エンジェル・コマンド", "エイリアン"],
    "mana": 1,
    "evolve_from": {"civs": ["light"], "types": ["creature"]},
    "keywords": ["triple_breaker"],
    "text": ("進化-自分の光のクリーチャー１体の上に置く。\n"
             "T・ブレイカー(このクリーチャーはシールドを３枚"
             "ブレイクする)\n"
             "このクリーチャーがアンタップされた時、自分の山札を"
             "一番下の２枚を残してすべて引く。その後、「S・"
             "トリガー」付き呪文を好きな枚数コストを支払わずに"
             "唱え、「S・トリガー」付きクリーチャーを好きな数"
             "コストを支払わずに召喚してもよい。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "untap", "subject": "self"},
         "effect": [
             {"op": "draw",
              "count": {"sum": [
                  {"count": {"zone": "deck", "owner": "you"}},
                  {"mul": [-1, 2]}]}},
             {"op": "choose",
              "select": {"zone": "hand", "owner": "you",
                         "filter": {"types": ["spell"],
                                    "keyword": "s_trigger"},
                         "count": "any"},
              "as": "sp"},
             {"op": "play_free",
              "select": {"ref": "sp", "count": "all"}},
             {"op": "choose",
              "select": {"zone": "hand", "owner": "you",
                         "filter": {"types": ["creature"],
                                    "keyword": "s_trigger"},
                         "count": "any"},
              "as": "cr"},
             {"op": "play_free",
              "select": {"ref": "cr", "count": "all"}}]}],
}


def test_s01_registered_form():
    d = find(CONV, "dmr02-s01")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _run(e):
    """自分の2回目の charge 決定まで進める（ターン1は実カードで
    攻撃してタップする）。"""
    charges0 = 0
    for _ in range(600):
        d = e.advance()
        assert d is not None, "自分の2回目の charge に到達しなかった"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge":
            if d["player"] == 0:
                charges0 += 1
                if charges0 == 2:
                    return
            e.answer([keys.index("pass")])
        elif d["kind"] == "main":
            e.answer([keys.index("pass")])
        elif d["kind"] == "attack":
            if (d["player"] == 0 and charges0 == 1
                    and "attack:dmr02-s01:player" in keys):
                e.answer([keys.index("attack:dmr02-s01:player")])
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer(list(range(d["min"])))
        elif d["kind"] == "choose_cards":
            e.answer(list(range(len(keys))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の2回目の charge に到達しなかった")


def test_s01_untap_trigger_draws_and_frees():
    """実カード: 攻撃でタップ → 次のターンのはじめにアンタップ
    して誘発。18枚引き、T1496 を無料で唱え（相手クリーチャーが
    タップ）、T207 を無料で召喚する。"""
    rules = full_rules()
    e = setup(rules,
              {"bz": ["dmr02-s01"], "hand": ["T1496", "T207"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5})
    _run(e)
    assert len(e.zlist("hand", 0)) == 19
    assert len(e.zlist("deck", 0)) == 1
    assert _defns(e, "bz", 0) == ["dmr02-s01", "T207"]
    assert _defns(e, "graveyard", 0) == ["T1496"]
    opp = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].controller == 1)
    assert e.s.cards[opp].tapped is True
