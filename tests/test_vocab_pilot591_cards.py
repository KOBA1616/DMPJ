"""語彙パイロット第591弾の実カード parse テスト（ラウンド625で登録）。

compare_card_cost_to_attacker 家族:
- dm22rp1-021 暴竜爵の爪: 自分のクリーチャーが攻撃
  する時、山札の上から1枚目を表向きにし、攻撃
  クリーチャーと同じコストのクリーチャーまたは
  タマシードなら出す。そうでなければ手札に加える。
  exists の同値対フィルタ（cost_le / cost_ge に
  {cost_of: event.subject}）＋「出す」は move
  reason: put（submit の lint が play_free の召喚
  扱いを警告したため登録後に修正し、この FORM で
  固定する）。
実挙動は踏み台の proto（T068 / T202 / T112 /
T1511 / T001）で固定する。山札は filler で一色にし、
公開されるカードを固定する。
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
    "id": "dm22rp1-021", "name": "暴竜爵の爪",
    "types": ["tamaseed"], "civs": ["fire"], "cost": 5,
    "mana": 1,
    "text": ("自分のクリーチャーが攻撃する時、自分の山札の"
             "上から１枚目を表向きにする。それが攻撃している"
             "クリーチャーと同じコストの、クリーチャーまたは"
             "タマシードなら出す。そうでなければ、手札に加える。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"]}}},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you",
                         "from_top": 1, "look": True, "count": 1},
              "as": "t"},
             {"op": "if",
              "cond": {"exists": {"ref": "t",
                                  "filter": {
                                      "types": ["creature",
                                                "tamaseed"],
                                      "cost_le": {
                                          "cost_of": "event.subject"},
                                      "cost_ge": {
                                          "cost_of": "event.subject"}}}},
              "then": [{"op": "move",
                        "select": {"ref": "t", "count": "all"},
                        "to": "bz", "reason": "put"}],
              "else": [{"op": "move",
                        "select": {"ref": "t", "count": "all"},
                        "to": "hand", "reason": "draw"}]}]}],
}


def test_021_registered_form():
    d = find(CONV, "dm22rp1-021")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_021_not_registered_anywhere_else():
    from tests._conv_cache import all_cards
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        p = CONV.parent / name
        ids = [c["id"] for c in all_cards(p)]
        assert "dm22rp1-021" not in ids, name


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _run(attacker, filler):
    rules = full_rules()
    e = setup(rules,
              {"bz": ["dm22rp1-021", attacker],
               "mana": ["T001"] * 3,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler=filler, deck_size=20)
    attacked = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            return e
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked \
                and f"attack:{attacker}:player" in keys:
            e.answer([keys.index(f"attack:{attacker}:player")])
            attacked = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_021_put_matching_creature():
    """実カード: コスト3の T068 の攻撃で公開された
    コスト3の T202 がバトルゾーンに出る。"""
    e = _run("T068", "T202")
    assert _defns(e, "bz", 0) == ["T068", "T202", "dm22rp1-021"]
    assert _defns(e, "hand", 0) == []
    assert len(e.zlist("deck", 0)) == 19


def test_021_put_matching_tamaseed():
    """実カード: コスト5の T112 の攻撃で公開された
    コスト5のタマシード T1511 がバトルゾーンに出る。"""
    e = _run("T112", "T1511")
    assert _defns(e, "bz", 0) == ["T112", "T1511", "dm22rp1-021"]
    assert _defns(e, "hand", 0) == []
    assert len(e.zlist("deck", 0)) == 19


def test_021_cost_mismatch_to_hand():
    """実カード: コスト不一致（T001・コスト2）は
    手札に加わる。"""
    e = _run("T068", "T001")
    assert _defns(e, "bz", 0) == ["T068", "dm22rp1-021"]
    assert _defns(e, "hand", 0) == ["T001"]
    assert len(e.zlist("deck", 0)) == 19
