"""第643弾 reveal_until_creature_power_compare の実カードテスト。
dm22ex1-070《緑神龍ディルガベジーダ / 偶発と弾幕の要塞》の登録形
照合と実挙動。プロトテスト（tests/test_vocab_pilot643.py）とは
別 invocation で実行すること。登録形は提出形と一致（source に
aliases は無い。dm29-s05／dmc64-011 はクリーチャー面のみの
単独カードとして別登録済みのため、このツインパクトの alias
ではない）。

実挙動は T1568 型と同形で、実カードで次を確認する。
- 呪文面: 公開したクリーチャーよりパワーが小さいクリーチャー
  を両プレイヤーともすべて破壊し、公開したカードを墓地に置く
- クリーチャー面: Q・ブレイカーでシールドを4つブレイクする
- クリーチャー面の破壊置換: スレイヤーに破壊されると墓地へは
  行かず山札に加えてシャッフルされる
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

CARD = "dm22ex1-070"

TEXT_CARD = ("緑神龍ディルガベジーダ: Q・ブレイカー（このクリーチャーは"
             "シールドを４つブレイクする）\nこのクリーチャーが破壊される時、"
             "墓地に置くかわりに山札に加えてシャッフルする。 ／ 偶発と弾幕の"
             "要塞: 自分の山札の上から、クリーチャーが出るまでカードを表向き"
             "にする。そのクリーチャーよりパワーが小さいクリーチャーをすべて"
             "破壊する。表向きにしたカードをすべて墓地に置く。")

FORM_CARD = {
    "id": CARD, "name": "緑神龍ディルガベジーダ / 偶発と弾幕の要塞",
    "mana": 1, "text": TEXT_CARD,
    "faces": [
        {"name": "緑神龍ディルガベジーダ",
         "types": ["creature"], "civs": ["nature"],
         "cost": 9, "power": 23000, "races": ["アース・ドラゴン"],
         "keywords": ["quad_breaker"],
         "abilities": [
             {"kind": "replace",
              "when": {"event": "move", "from": "bz", "to": "graveyard",
                       "reason": "destroy", "subject": "self"},
              "instead": [
                  {"op": "move",
                   "select": {"ref": "event.subject", "count": 1},
                   "to": "deck", "reason": "put"},
                  {"op": "shuffle"}]},
         ]},
        {"name": "偶発と弾幕の要塞",
         "types": ["spell"], "civs": ["water", "fire"], "cost": 5,
         "spell": [
             {"op": "reveal_until",
              "filter": {"types": ["creature"]},
              "as": "hit", "rest_as": "rest"},
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "any",
                         "filter": {"types": ["creature"],
                                    "power_le": {"sum": [
                                        {"power_of": {"ref": "hit"}},
                                        -1]}},
                         "count": "all"}},
             {"op": "move",
              "select": {"ref": "hit", "count": "all"},
              "to": "graveyard", "reason": "put"},
             {"op": "move",
              "select": {"ref": "rest", "count": "all"},
              "to": "graveyard", "reason": "put"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot643_cards_parse(rules):
    d = find(CONV, CARD)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_CARD
    assert "aliases" not in d["source"]
    parse_card(d, TABLES)
    assert find(REAL_Y, CARD) is None


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _zone_defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _drive(e, play=None, attack_plan=(), stop=None, limit=600):
    state = {"played": False, "attacked": 0}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and play is not None \
                and not state["played"] and play in keys:
            state["played"] = True
            e.answer([keys.index(play)])
        elif kind == "attack" and state["attacked"] < len(attack_plan):
            p, atk, tgt = attack_plan[state["attacked"]]
            if d.get("player") == p:
                want = f"attack:{atk}:{tgt}"
                if want in keys:
                    e.answer([keys.index(want)])
                    state["attacked"] += 1
                elif "pass" in keys:
                    e.answer([keys.index("pass")])
                else:
                    e.answer(list(range(d.get("min", 0))))
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            e.answer([0])
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif kind in ("charge", "main"):
            e.answer([keys.index("pass")] if "pass" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def test_pilot643_cards_spell_reveals_destroys_smaller_and_mills(rules):
    """実カード: 呪文面で T003（rest）→T142（hit、13000）と公開し、
    13000未満のクリーチャーを両プレイヤーともすべて破壊し、
    公開した2枚を墓地に置く。"""
    e = setup(rules,
              {"hand": [CARD],
               "mana": ["T133", "T133", "T133", "T143", "T143"],
               "bz": ["T001"], "shield": ["T001"] * 5,
               "deck": ["T001"] * 13 + ["T142", "T003"]},
              {"bz": ["T001", "T002"], "shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, play=f"play:{CARD}:1",
                stop=lambda e: _in_zone(e, "graveyard", 0, "T142"))
    assert st["played"]
    assert _in_zone(e, "graveyard", 0, "T142")
    assert _in_zone(e, "graveyard", 0, "T003")
    assert "T142" not in _zone_defns(e, "deck", 0)
    assert "T003" not in _zone_defns(e, "deck", 0)
    assert _in_zone(e, "graveyard", 0, "T001")
    assert _in_zone(e, "graveyard", 1, "T001")
    assert _in_zone(e, "graveyard", 1, "T002")


def test_pilot643_cards_creature_face_quad_breaks(rules):
    """実カード: クリーチャー面の攻撃でシールドを4つブレイクする。"""
    e = setup(rules,
              {"hand": [CARD], "mana": ["T001"] * 9,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, play=f"play:{CARD}:0",
                attack_plan=((0, CARD, "player"),),
                stop=lambda e: len(e.zlist("shield", 1)) == 1)
    assert st["played"]
    assert st["attacked"] == 1
    assert len(e.zlist("shield", 1)) == 1
    assert _in_zone(e, "bz", 0, CARD)


def test_pilot643_cards_destroy_replaced_by_deck_shuffle(rules):
    """実カード: スレイヤーに破壊されると墓地へは行かず
    山札に加えてシャッフルされる。"""
    e = setup(rules,
              {"bz": [CARD], "shield": ["T001"] * 5},
              {"bz": ["T1076"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T1076")].tapped = True
    st = _drive(e, attack_plan=((0, CARD, "T1076"),),
                stop=lambda e: _in_zone(e, "deck", 0, CARD))
    assert st["attacked"] == 1
    assert _in_zone(e, "deck", 0, CARD)
    assert not _in_zone(e, "graveyard", 0, CARD)
    assert _in_zone(e, "graveyard", 1, "T1076")
