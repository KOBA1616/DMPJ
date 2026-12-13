"""語彙パイロット第614弾: battle_win_grant
（自分の名前に《NEX》とあるクリーチャーがバトルする時、
このクリーチャーを破壊してもよい。そうした場合、その
クリーチャーをアンタップし、バトルに勝たせる、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 「バトルする時」は battle_start の両面誘発（第75弾）:
  攻撃側は when {event: battle_start, subject:
  {owner: you, filter: {...}}}、守備側（ブロック側）は
  when {event: battle_start, opponent: {owner: you,
  filter: {...}}}。第三者観測形の subject 辞書は
  第2245行（手札誘発）の先例どおり。
- 「名前に《NEX》とある」は filter の name_has: NEX
  （部分一致。第611弾の name_has: 漢 と同形）。
- 「破壊してもよい。そうした場合」は may の body に
  destroy {select: {ref: self}, as: d} ＋
  if {exists: {ref: d}} を置く形（destroy の as 束縛と
  exists 分岐は第612弾 dmrp15-s03 の登録形）。
- 「バトルに勝たせる」は modify {mod:
  {win_all_battles: true}, duration: during_attack}
  （win_all_battles は第600弾の登録済み mod。
  during_attack は攻撃の終わり（510.2）で失効する
  ため、このバトル限りの原義に合う。end_of_turn では
  アンタップ後に別のバトルまで勝ってしまう）。
- T1534 ルピア型: dmc67-016 と同形。
- T1535 ボルシャック・NEX型: 名前に NEX を含む
  踏み台バニラ（name_has は部分一致のため、名前に
  対象文字列を含める）。
踏み台: T1085（試験用強ブロッカー、パワー6000。
ブロック役／攻撃役）、T001（NEX でない自分の
クリーチャー役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1534 = (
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

FORM_1534 = {
    "id": "T1534", "name": "T1534 ルピア型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 4, "power": 3000, "races": ["ファイアー・バード"],
    "mana": 1, "text": TEXT_1534,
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
    return load_rules()


def test_pilot614_parse_and_skeleton():
    d = find(PROTO, "T1534")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1534
    parse_card(d, TABLES)
    parse_card(find(PROTO, "T1535"), TABLES)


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
    """attacker（attacker_owner のクリーチャー）がプレイヤー
    攻撃し、blocker がブロックする。ルピアの may には
    may_answer で答える。バトル解決後、相手（attacker_owner
    でない側）の charge 決定まで進める。
    may が提示されたかどうかを返す。"""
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


def test_pilot614_attacker_side_wins(rules):
    """攻撃側: 自分の NEX（パワー3000）がプレイヤー攻撃し、
    相手のパワー6000にブロックされる。ルピアを破壊すると
    NEX はアンタップされ、バトルに勝つ。"""
    e = setup(rules,
              {"bz": ["T1534", "T1535"], "shield": ["T001"] * 5},
              {"bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_may = _drive_battle(e, 0, "T1535", "T1085", "yes")
    assert saw_may
    assert _defns(e, "graveyard", 1) == ["T1085"]   # ブロッカーは破壊
    assert "T1535" in _defns(e, "bz", 0)            # NEX は場に残る
    assert _tapped(e, 0, "T1535") is False          # アンタップされた
    assert _defns(e, "graveyard", 0) == ["T1534"]   # ルピアは墓地へ
    assert len(e.zlist("shield", 1)) == 5           # ブロックされたので無傷


def test_pilot614_attacker_side_decline(rules):
    """対照: ルピアの破壊を拒否すると、NEX は通常どおり
    パワー負けして破壊される。"""
    e = setup(rules,
              {"bz": ["T1534", "T1535"], "shield": ["T001"] * 5},
              {"bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_may = _drive_battle(e, 0, "T1535", "T1085", "no")
    assert saw_may
    assert _defns(e, "graveyard", 0) == ["T1535"]
    assert "T1085" in _defns(e, "bz", 1)
    assert "T1534" in _defns(e, "bz", 0)


def test_pilot614_defender_side_wins(rules):
    """守備側: 相手のパワー6000がプレイヤー攻撃し、自分の
    NEX（パワー3000）がブロックする。ルピアを破壊すると
    NEX はバトルに勝ち、攻撃クリーチャーは破壊される。"""
    e = setup(rules,
              {"bz": ["T1534", "T1535"], "shield": ["T001"] * 5},
              {"bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_may = _drive_battle(e, 1, "T1085", "T1535", "yes")
    assert saw_may
    assert _defns(e, "graveyard", 1) == ["T1085"]
    assert "T1535" in _defns(e, "bz", 0)
    assert _defns(e, "graveyard", 0) == ["T1534"]
    assert len(e.zlist("shield", 0)) == 5


def test_pilot614_defender_side_without_lupia(rules):
    """対照: ルピアがいなければ、ブロックした NEX は
    通常どおりパワー負けして破壊される（may も出ない）。"""
    e = setup(rules,
              {"bz": ["T1535"], "shield": ["T001"] * 5},
              {"bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_may = _drive_battle(e, 1, "T1085", "T1535", "yes")
    assert not saw_may
    assert _defns(e, "graveyard", 0) == ["T1535"]
    assert "T1085" in _defns(e, "bz", 1)


def test_pilot614_non_nex_battle_no_trigger(rules):
    """対照: NEX でない自分のクリーチャーのバトルでは
    ルピアは誘発しない（may が提示されない）。"""
    e = setup(rules,
              {"bz": ["T1534", "T001"], "shield": ["T001"] * 5},
              {"bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_may = _drive_battle(e, 0, "T001", "T1085", "yes")
    assert not saw_may
    assert "T1534" in _defns(e, "bz", 0)
    assert _defns(e, "graveyard", 0) == ["T001"]
