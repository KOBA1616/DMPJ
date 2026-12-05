"""語彙パイロット第583弾: highest_power_condition
（自分のターンの終わりに、自分のクリーチャーのパワーが
一番大きければ、カードを２枚引く、pure 1件）。

新語彙なし。部品はすべて確立済み:
- 「自分のクリーチャーのパワーが一番大きければ」は
  第582弾の確立形: (1) max_power {zone: bz, owner: you} >
  max_power {zone: bz, owner: opp}、(2) count {zone: bz,
  owner: any, filter: {power_ge: {max_power: 自分の最大}}}
  == 1（同点排除。フィルタの power_ge は式値を取る）。
- ハイパー面限定は条件 {hyper: true} を all で結ぶ
  （第559弾の確立形）。解放はキーワード z_rush の常在処理
  （シールドが離れた時点で場の Zラッシュ持ち全員の
  hyper 旗が立つ。def の hyper フィールドは要らない）。
- 「自分のターンの終わりに」は trigger {when:
  {event: turn_end, player: you}}（第573・607弾の確立形）。
  効果は op draw {count: 2}（任意でないため may は
  重ねない）。
残っていた dm26rp1-021 は max_power 式（第219弾）と
同点排除の数え（第582弾）が入る前に「最大パワーの条件を
表す語彙が無い」とされたドリフト。
- T1503 オルメガス型: dm26rp1-021 と同形。
踏み台: T001（小型・山札・マナ・盾役）/ T068（相手の
中型 5000）/ T142（相手の巨獣 13000）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1503 = ("マッハファイター（このクリーチャーは、出た"
             "ターンの間、タップまたはアンタップしている"
             "クリーチャーを攻撃できる）\n"
             "このクリーチャーは、このクリーチャーより"
             "パワーが小さいクリーチャーにブロックされない。\n"
             "Zラッシュ（シールドが離れたら、次の自分の"
             "ターンのはじめまで、このクリーチャーの"
             "ハイパーモードを解放する）\n"
             "T・ブレイカー（このクリーチャーはシールドを"
             "３つブレイクする）\n"
             "自分のターンの終わりに、自分のクリーチャーの"
             "パワーが一番大きければ、カードを２枚引く。")

_MAX_YOU = {"max_power": {"zone": "bz", "owner": "you",
                          "filter": {"types": ["creature"]}}}

_COND_LARGEST = [
    {"cmp": [_MAX_YOU, ">",
             {"max_power": {"zone": "bz", "owner": "opp",
                            "filter": {"types": ["creature"]}}}]},
    {"cmp": [{"count": {"zone": "bz", "owner": "any",
                        "filter": {"types": ["creature"],
                                   "power_ge": _MAX_YOU}}},
             "==", 1]}]

FORM_1503 = {
    "id": "T1503", "name": "T1503 オルメガス型",
    "types": ["creature"], "civs": ["nature"], "cost": 4,
    "power": 4000, "races": ["ゴッド", "超化獣"], "mana": 1,
    "keywords": ["z_rush"], "text": TEXT_1503,
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"power": 8000}, "if": {"hyper": True}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"allow": [{"action": "attack_creature",
                                 "other": {"tapped": False}}]},
              "duration": "end_of_turn"}]},
        {"kind": "static", "affects": "self",
         "mod": {"grant": ["triple_breaker"]},
         "if": {"hyper": True}},
        {"kind": "static", "affects": "self",
         "if": {"hyper": True},
         "mod": {"deny": [{"action": "be_blocked",
                           "other": {"power_le":
                                     {"sum": [{"power_of": "self"},
                                              -1]}}}]}},
        {"kind": "trigger",
         "when": {"event": "turn_end", "player": "you"},
         "if": {"all": [{"hyper": True}] + _COND_LARGEST},
         "effect": [{"op": "draw", "count": 2}]}],
}


def test_pilot583_parse_and_skeleton():
    d = find(PROTO, "T1503")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1503
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _hyper_flags(e):
    return [e.s.cards[c].hyper for c in e.zlist("bz", 0)
            if e.s.cards[c].controller == 0
            and e.s.cards[c].defn == "T1503"]


def _run(rules, own_bz, foe_bz, attack):
    """自分のターン１を進め、相手の charge 決定（＝自分の
    ターンが終わった直後）まで進める。attack=True なら
    T1503 で相手プレイヤーを攻撃する（シールドブレイクで
    Zラッシュが解放される）。"""
    e = setup(rules,
              {"bz": own_bz, "mana": ["T001"] * 3,
               "shield": ["T001"] * 5},
              {"bz": foe_bz, "shield": ["T001"] * 5},
              filler="T001", deck_size=10)
    attacked = False
    first = True
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "charge" and d["player"] == 1 and not first:
            return e, attacked
        first = False
        keys = [o["key"] for o in d["options"]]
        if attack and not attacked and d["kind"] == "attack" \
                and "attack:T1503:player" in keys:
            e.answer([keys.index("attack:T1503:player")])
            attacked = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "yes_no" and d["player"] == 0:
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_pilot583_break_releases_hyper_and_draws(rules):
    """T1503 が相手プレイヤーを攻撃してシールドを
    ブレイクすると Zラッシュでハイパーが解放され
    （4000→12000 で最大・単独）、自分のターンの終わりに
    ２枚引く（先攻１ターン目は開始ドローがないため、
    手札は効果の２枚だけ。山札は２枚だけ減る）。"""
    e, attacked = _run(rules, ["T1503", "T001"], ["T068"],
                       attack=True)
    assert attacked
    assert _hyper_flags(e) == [True]
    assert _defns(e, "hand", 0) == ["T001", "T001"]
    assert len(e.zlist("deck", 0)) == 8
    # 相手の手札は、ブレイクされたシールド1枚＋ターン
    # 開始ドロー1枚（停止点は相手の charge 決定）
    assert len(_defns(e, "hand", 1)) == 2


def test_pilot583_no_draw_without_hyper(rules):
    """対照: 攻撃しなければシールドは離れずハイパーは
    解放されない。T1503（4000）が相手の最大（1000）より
    大きく単独最大でも、ハイパー条件を欠くため引かない。"""
    e, attacked = _run(rules, ["T1503"], ["T001"], attack=False)
    assert not attacked
    assert _hyper_flags(e) == [False]
    assert _defns(e, "hand", 0) == []
    assert len(e.zlist("deck", 0)) == 10


def test_pilot583_no_draw_on_tie(rules):
    """対照: T1503 が２体いると、ブレイクで両方とも
    ハイパーが解放され 12000 同点となり、「一番大きい」
    を満たさず引かない。"""
    e, attacked = _run(rules, ["T1503", "T1503"], ["T068"],
                       attack=True)
    assert attacked
    assert _hyper_flags(e) == [True, True]
    assert _defns(e, "hand", 0) == []
    assert len(e.zlist("deck", 0)) == 10


def test_pilot583_no_draw_when_opponent_is_larger(rules):
    """対照: 相手に 13000 がいれば、ハイパー解放
    （12000）でも最大にならず引かない。"""
    e, attacked = _run(rules, ["T1503"], ["T142"], attack=True)
    assert attacked
    assert _hyper_flags(e) == [True]
    assert _defns(e, "hand", 0) == []
    assert len(e.zlist("deck", 0)) == 10
