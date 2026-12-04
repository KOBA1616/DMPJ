"""第614弾 battle_win_grant の実カードテスト。
dmc67-016《トッパ・ルピア》の登録形照合と実挙動。
プロトテスト（tests/test_vocab_pilot614.py）とは別
invocation で実行すること。踏み台はプロトテストと
同じ（T1535＝NEX 型、T1085＝強ブロッカー、T001）。
登録形は提出形と一致（source 以外）。partial の
text は退化値だったため公式全文で補ってある。
aliases（dm33-049 / dm33-049hc）は validate が
自動付与したもので、rejects に独自行は無かった。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TEXT = (
    "名前に《NEX》とある自分のクリーチャーがバトルする時、"
    "このクリーチャーを破壊してもよい。そうした場合、"
    "そのクリーチャーをアンタップし、バトルに勝たせる。")

_MAY_BODY = [
    {"op": "destroy", "select": {"ref": "self"}, "as": "d"},
    {"op": "if", "cond": {"exists": {"ref": "d"}},
     "then": [
         {"op": "untap", "select": {"ref": "event.subject"}},
         {"op": "modify", "select": {"ref": "event.subject"},
          "mod": {"win_all_battles": True},
          "duration": "during_attack"}]}]

_MAY_BODY_DEF = [
    {"op": "destroy", "select": {"ref": "self"}, "as": "d"},
    {"op": "if", "cond": {"exists": {"ref": "d"}},
     "then": [
         {"op": "untap", "select": {"ref": "event.opponent"}},
         {"op": "modify", "select": {"ref": "event.opponent"},
          "mod": {"win_all_battles": True},
          "duration": "during_attack"}]}]

_NEX_FILTER = {"types": ["creature"], "name_has": "NEX"}

FORM = {
    "id": "dmc67-016", "name": "トッパ・ルピア",
    "types": ["creature"], "civs": ["fire"],
    "cost": 4, "power": 3000, "races": ["ファイアー・バード"],
    "mana": 1, "text": TEXT,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "battle_start",
                  "subject": {"owner": "you", "filter": _NEX_FILTER}},
         "effect": [{"op": "may", "body": _MAY_BODY}]},
        {"kind": "trigger",
         "when": {"event": "battle_start",
                  "opponent": {"owner": "you", "filter": _NEX_FILTER}},
         "effect": [{"op": "may", "body": _MAY_BODY_DEF}]}],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dmc67_016_form():
    d = find(CONV, "dmc67-016")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert d["source"]["aliases"] == ["dm33-049", "dm33-049hc"]
    assert find(REAL_Y, "dmc67-016") is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _tapped(e, p, defn):
    cid = next(c for c in e.zlist("bz", p)
               if e.s.cards[c].defn == defn
               and e.s.cards[c].controller == p)
    return e.s.cards[cid].tapped


def _drive_battle(e, attacker_owner, attacker, blocker, may_answer,
                  max_steps=600):
    saw_may = False
    attacked = False
    blocked = False
    stop_player = 1 - attacker_owner
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if (attacked and blocked and d["kind"] == "charge"
                and d["player"] == stop_player):
            return saw_may
        if d["kind"] == "attack" and d["player"] == attacker_owner \
                and not attacked:
            key = f"attack:{attacker}:player"
            if key in keys:
                e.answer([keys.index(key)])
                attacked = True
                continue
        if d["kind"] == "block" and not blocked:
            idx = next((i for i, o in enumerate(d["options"])
                        if o.get("cid") is not None
                        and e.s.cards[o["cid"]].defn == blocker),
                       None)
            if idx is not None:
                e.answer([idx])
                blocked = True
                continue
        if d["kind"] == "yes_no":
            saw_may = True
            e.answer([keys.index(may_answer)])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("バトルの解決に到達しなかった")


def test_dmc67_016_attacker_side_wins(rules):
    """攻撃側: NEX（パワー3000）が相手の強ブロッカー
    （パワー6000）にブロックされる。ルピアを破壊すると
    NEX はアンタップされ、バトルに勝つ。"""
    e = setup(rules,
              {"bz": ["dmc67-016", "T1535"], "shield": ["T001"] * 5},
              {"bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_may = _drive_battle(e, 0, "T1535", "T1085", "yes")
    assert saw_may
    assert _defns(e, "graveyard", 1) == ["T1085"]
    assert "T1535" in _defns(e, "bz", 0)
    assert _tapped(e, 0, "T1535") is False
    assert _defns(e, "graveyard", 0) == ["dmc67-016"]
    assert len(e.zlist("shield", 1)) == 5


def test_dmc67_016_defender_side_wins(rules):
    """守備側: 相手の強ブロッカーがプレイヤー攻撃し、
    NEX がブロックする。ルピアを破壊すると NEX は
    バトルに勝ち、攻撃クリーチャーは破壊される。"""
    e = setup(rules,
              {"bz": ["dmc67-016", "T1535"], "shield": ["T001"] * 5},
              {"bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_may = _drive_battle(e, 1, "T1085", "T1535", "yes")
    assert saw_may
    assert _defns(e, "graveyard", 1) == ["T1085"]
    assert "T1535" in _defns(e, "bz", 0)
    assert _defns(e, "graveyard", 0) == ["dmc67-016"]
    assert len(e.zlist("shield", 0)) == 5


def test_dmc67_016_decline(rules):
    """対照: 破壊を拒否すると NEX は通常どおり
    パワー負けして破壊され、ルピアは場に残る。"""
    e = setup(rules,
              {"bz": ["dmc67-016", "T1535"], "shield": ["T001"] * 5},
              {"bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_may = _drive_battle(e, 0, "T1535", "T1085", "no")
    assert saw_may
    assert _defns(e, "graveyard", 0) == ["T1535"]
    assert "dmc67-016" in _defns(e, "bz", 0)
    assert "T1085" in _defns(e, "bz", 1)
