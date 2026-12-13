"""語彙パイロット第611弾: attack_event_trigger
（自分の《漢》と名前にあるクリーチャーが攻撃する時の
誘発、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 他者の攻撃イベントの観測は when {event: attack,
  subject: {owner: you, filter: {...}}} の第三者観測形
  （dm30-041／dm24rp1-066 先例、第319弾形A）。
  フィルタの name_has は名前の部分一致（FILTER_KEYS）。
- シンパシー（名前フィルタ）は第605弾の race_has
  フィルタ形と同じ static {zone: hand, affects: self,
  mod: {cost: {amount, count: <selector>}, cost_min}}
  で、count のフィルタを name_has に替えたもの。
- 「自分の他の〜すべてに power と breaks_add」は
  static {affects: {owner: you, filter: {...},
  other: true}, mod: {power, breaks_add}} の確立形
  （dm22ex2-061 の「他のコマンド」＝ other: true 先例）。
- マナゾーンから出すのは may [move {select:
  {zone: mana, ...}, to: bz, reason: put}]
  （dm05-005 先例。原文に召喚が無いため put）。
- T1531 ガッツリ型: dmrp07-026 と同形。
踏み台: dmex08-130《The タンタン漢》（バニラの
実カード。名前フィルタの照合対象）、T1263
（パワー7000のバニラ。+4000 の有無で勝敗が
分かれる）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1531 = (
    "シンパシー：《漢》と名前にあるクリーチャー（この"
    "クリーチャーを召喚する時支払うコストは、バトル"
    "ゾーンにある自分の《漢》と名前にあるクリーチャー"
    "１体につき１少なくなる。ただしコストは０以下に"
    "ならない）W・ブレイカー（このクリーチャーは"
    "シールドを２つブレイクする）自分の他の、《漢》と"
    "名前にあるクリーチャーはすべて、パワーを+4000"
    "され、シールドをさらに１つブレイクする。自分の"
    "《漢》と名前にあるクリーチャーが攻撃する時、《漢》"
    "と名前にあるクリーチャーを１体、自分のマナゾーン"
    "からバトルゾーンに出してもよい。")

FORM_1531 = {
    "id": "T1531", "name": "T1531 ガッツリ漢型",
    "types": ["creature"], "civs": ["nature"],
    "cost": 7, "power": 9000, "races": ["ジョーカーズ"],
    "mana": 1, "keywords": ["double_breaker"],
    "text": TEXT_1531,
    "abilities": [
        {"kind": "static", "zone": "hand", "affects": "self",
         "mod": {"cost": {"amount": -1,
                          "count": {"zone": "bz", "owner": "you",
                                    "filter": {
                                        "types": ["creature"],
                                        "name_has": "漢"}}},
                 "cost_min": 0}},
        {"kind": "static",
         "affects": {"owner": "you",
                     "filter": {"types": ["creature"],
                                "name_has": "漢"},
                     "other": True},
         "mod": {"power": 4000, "breaks_add": 1}},
        {"kind": "trigger",
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "name_has": "漢"}}},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move",
                   "select": {"zone": "mana", "owner": "you",
                              "filter": {"types": ["creature"],
                                         "name_has": "漢"},
                              "count": 1},
                   "to": "bz", "reason": "put"}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    # 踏み台に実カード（converted）を使うため full_rules
    # （tests.conftest の再 import で DMSIM_SKIP_CONVERTED が
    # 戻るので、import 時の pop では足りない）
    return full_rules()


def test_pilot611_parse_and_skeleton():
    d = find(PROTO, "T1531")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1531
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def test_pilot611_sympathy_reduces_cost(rules):
    """《漢》2体で 7-2=5 になり、マナ5枚で召喚できる。"""
    e = setup(rules,
              {"hand": ["T1531"],
               "bz": ["dmex08-130", "dmex08-130"],
               "mana": ["T001"] * 5, "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    for _ in range(300):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] == "attack" and d["player"] == 0:
            break
        if not played and d["kind"] == "main" \
                and d["player"] == 0 and "play:T1531" in keys:
            e.answer([keys.index("play:T1531")])
            played = True
        elif d["kind"] == "pay_mana":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played
    assert "T1531" in _defns(e, "bz", 0)


def test_pilot611_no_reduction_without_kan(rules):
    """対照: 《漢》でないクリーチャーでは軽減されず、
    マナ6枚では召喚が提示されない。"""
    e = setup(rules,
              {"hand": ["T1531"], "bz": ["T001", "T001"],
               "mana": ["T001"] * 6, "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    for _ in range(60):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0:
            assert "play:T1531" not in keys
            return
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("main decision never reached")


def _attack_player(e, attacker, may_answer, max_steps=400):
    """attacker でプレイヤーを攻撃し、攻撃時誘発の may に
    may_answer で答え、相手の charge 決定まで進める。"""
    attacked = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if attacked and d["kind"] == "charge" and d["player"] == 1:
            return
        if not attacked and d["kind"] == "attack" \
                and d["player"] == 0:
            key = f"attack:{attacker}:player"
            assert key in keys, keys
            e.answer([keys.index(key)])
            attacked = True
        elif d["kind"] == "yes_no":
            e.answer([keys.index(may_answer)])
        elif d["kind"] == "choose_cards":
            idx = next((i for i, o in enumerate(d["options"])
                        if o.get("cid") is not None
                        and e.s.cards[o["cid"]].defn
                        == "dmex08-130"), 0)
            e.answer([idx])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_pilot611_other_kan_gets_extra_break(rules):
    """他の《漢》（タンタン漢）は breaks_add で
    シールドを2つブレイクする（5→3）。"""
    e = setup(rules,
              {"bz": ["T1531", "dmex08-130"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _attack_player(e, "dmex08-130", "no")
    assert len(e.zlist("shield", 1)) == 3


def test_pilot611_self_gets_no_bonus(rules):
    """対照: 自分自身は breaks_add を得ない
    （W・ブレイカーの2つのまま。5→3）。"""
    e = setup(rules,
              {"bz": ["T1531"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _attack_player(e, "T1531", "no")
    assert len(e.zlist("shield", 1)) == 3


def test_pilot611_attack_trigger_puts_from_mana(rules):
    """自分の《漢》が攻撃する時、マナゾーンの《漢》を
    1体バトルゾーンに出せる。候補が1枚だけなので
    選択決定は出ず自動で決まる。"""
    e = setup(rules,
              {"bz": ["T1531"],
               "mana": ["dmex08-130", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _attack_player(e, "T1531", "yes")
    assert "dmex08-130" in _defns(e, "bz", 0)
    assert "dmex08-130" not in _defns(e, "mana", 0)


def _battle_with_t1263(rules, with_t1531):
    """相手の T1263（7000）に先に攻撃させてタップさせ、
    次の自分のターンにタンタン漢で攻撃してバトルさせる。
    バトル解決後の相手の charge 決定まで進めた局面を返す
    （対照側は攻撃役が残らず attack 決定自体が出ない）。"""
    my_bz = ["dmex08-130"] + (["T1531"] if with_t1531 else [])
    e = setup(rules,
              {"bz": my_bz, "shield": ["T001"] * 5},
              {"bz": ["T1263"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    opp_attacked = my_attacked = False
    for _ in range(800):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if my_attacked and d["kind"] == "charge" \
                and d["player"] == 1:
            return e
        if d["kind"] == "attack" and d["player"] == 1 \
                and not opp_attacked \
                and "attack:T1263:player" in keys:
            e.answer([keys.index("attack:T1263:player")])
            opp_attacked = True
        elif d["kind"] == "attack" and d["player"] == 0 \
                and opp_attacked and not my_attacked \
                and "attack:dmex08-130:T1263" in keys:
            e.answer([keys.index("attack:dmex08-130:T1263")])
            my_attacked = True
        elif d["kind"] == "yes_no":
            e.answer([keys.index("no")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("バトルの解決に到達しなかった")


def test_pilot611_other_kan_wins_battle_with_bonus(rules):
    """他の《漢》は +4000 で 9000 になり、パワー7000の
    T1263 に勝つ。"""
    e = _battle_with_t1263(rules, True)
    assert "T1263" in _defns(e, "graveyard", 1)
    assert "dmex08-130" in _defns(e, "bz", 0)


def test_pilot611_other_kan_loses_battle_without_bonus(rules):
    """対照: T1531 がいなければ 5000 のまま負ける。"""
    e = _battle_with_t1263(rules, False)
    assert "dmex08-130" in _defns(e, "graveyard", 0)
    assert "T1263" in _defns(e, "bz", 1)
