"""語彙パイロット第571弾: smallest_cost_all_destroy
（タマシードから進化していれば、相手は自身のコストが一番小さい
クリーチャーとタマシードをすべて破壊する、pure 1件）。

新規語彙は足さない:
- 「タマシードから進化していれば」は exists {under_of: self,
  filter: {types: [tamaseed]}}（dm25sd2-007 / dm23ex2-099 の
  登録先例）。
- 「コストが一番小さい〜をすべて」は selector の extremal:
  min_cost（第508弾）＋ count: all。extremal は同点の候補を
  すべて残すため、最小コストのクリーチャーとタマシードが
  まとめて対象になる。破壊の実行者が相手でも、対象は全数で
  選択が入らないため destroy {owner: opp} で等価。
残っていた dmrp21-005 は split がこの組み合わせを組まなかった
だけのドリフトだった。攻撃時／離脱時の手札交換は partial の
構築済み（move reason: discard＋draw）をそのまま使う。
- T1489 ソルフェニ型: dmrp21-005 と同形。
踏み台: T1055（火のタマシード進化元）/ T941（火のクリーチャー
進化元）/ T811・T633（相手のタマシード）/ T001・T142（相手の
クリーチャー）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1489 = ("スター進化：レクスターズまたは火のクリーチャー"
             "１体の上に置く。\nW・ブレイカー\n"
             "このクリーチャーが出た時、タマシードから進化して"
             "いれば、相手は自身のコストが一番小さい、クリーチャーと"
             "タマシードをすべて破壊する。\n"
             "このクリーチャーが攻撃する時またはこのカードが"
             "離れた時、自分の手札を１枚捨て、カードを２枚引く。")

_DISCARD_DRAW = [
    {"op": "move",
     "select": {"zone": "hand", "owner": "you", "count": 1},
     "to": "graveyard", "reason": "discard"},
    {"op": "draw", "count": 2}]

FORM_1489 = {
    "id": "T1489", "name": "T1489 ソルフェニ型",
    "types": ["creature", "evolution"], "civs": ["fire"], "cost": 4,
    "power": 6000, "races": ["フェニックス", "鬼レクスターズ"],
    "mana": 1, "star": True,
    "evolve_from": {"any_of": [{"race_has": "レクスターズ"},
                                {"civs": ["fire"]}]},
    "keywords": ["double_breaker"], "text": TEXT_1489,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "if",
              "cond": {"exists": {"under_of": "self",
                                  "filter": {"types": ["tamaseed"]}}},
              "then": [
                  {"op": "destroy",
                   "select": {"zone": "bz", "owner": "opp",
                              "filter": {"types": ["creature",
                                                   "tamaseed"]},
                              "extremal": "min_cost",
                              "count": "all"}}]}]},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [dict(x) for x in _DISCARD_DRAW]},
        {"kind": "trigger",
         "when": {"event": "move", "from": "bz", "subject": "self"},
         "effect": [dict(x) for x in _DISCARD_DRAW]}],
}


def test_pilot571_parse_and_skeleton():
    d = find(PROTO, "T1489")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1489
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _evolve_and_settle(e, base_defn):
    """T1489 を base_defn の上に進化させ、CIP を解決しきる。"""
    played = False
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and not played \
                and "play:T1489" in keys:
            e.answer([keys.index("play:T1489")])
            played = True
        elif d["kind"] == "choose_evo_source":
            hit = next((i for i, o in enumerate(d["options"])
                        if e.s.cards[o["cid"]].defn == base_defn), None)
            e.answer([hit] if hit is not None
                     else list(range(d["min"])))
        elif d["kind"] in ("pay_mana", "choose_cards"):
            e.answer(list(range(d["min"])))
        elif d["kind"] == "yes_no":
            e.answer([keys.index("no")] if "no" in keys else [0])
        elif played and d["kind"] in ("attack", "charge"):
            break
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played


_FOES = ["T001", "T811", "T633", "T142"]


def test_pilot571_tamaseed_base_destroys_smallest(rules):
    """タマシード（T1055）から進化: 相手の最小コスト（2）の
    クリーチャー T001 とタマシード T811 が破壊され、
    コスト3の T633 とコスト7の T142 は残る。"""
    e = setup(rules,
              {"hand": ["T1489"], "bz": ["T1055"],
               "mana": ["T1442"] * 4, "shield": ["T001"] * 5},
              {"bz": list(_FOES), "shield": ["T001"] * 5})
    _evolve_and_settle(e, "T1055")
    assert sorted(_defns(e, "graveyard", 1)) == ["T001", "T811"]
    assert sorted(_defns(e, "bz", 1)) == ["T142", "T633"]


def test_pilot571_creature_base_no_destroy(rules):
    """対照: クリーチャー（T941）から進化では何も破壊されない。"""
    e = setup(rules,
              {"hand": ["T1489"], "bz": ["T941"],
               "mana": ["T1442"] * 4, "shield": ["T001"] * 5},
              {"bz": list(_FOES), "shield": ["T001"] * 5})
    _evolve_and_settle(e, "T941")
    assert _defns(e, "graveyard", 1) == []
    assert sorted(_defns(e, "bz", 1)) == sorted(_FOES)


def test_pilot571_attack_trigger_discard_draw(rules):
    """攻撃時: 手札を1枚捨てて2枚引く（手札 2→3）。"""
    e = setup(rules,
              {"bz": ["T1489"], "hand": ["T001", "T001"],
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    attacked = False
    for _ in range(400):
        if attacked and len(e.zlist("hand", 0)) == 3:
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and not attacked \
                and "attack:T1489:player" in keys:
            e.answer([keys.index("attack:T1489:player")])
            attacked = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] in ("choose_shields", "choose_cards",
                           "choose_breaker"):
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert attacked
    assert len(e.zlist("hand", 0)) == 3
    assert len(e.zlist("graveyard", 0)) == 1


def test_pilot571_leave_trigger_on_battle_loss(rules):
    """離脱時: 先に相手の T142 に攻撃させてタップさせ、返しに
    T1489 で攻撃してバトルに負けると、攻撃時分と合わせて
    手札交換が2回働く（手札は盾の手札化＋ドロー込みで 4→8、
    T1489 は墓地）。"""
    e = setup(rules,
              {"bz": ["T1489"], "hand": ["T001"] * 4,
               "shield": ["T001"] * 5},
              {"bz": ["T142"], "shield": ["T001"] * 5})
    foe_attacked = False
    attacked = False
    for _ in range(600):
        if "T1489" in _defns(e, "graveyard", 0) \
                and len(e.zlist("hand", 0)) == 8:
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 1 \
                and not foe_attacked \
                and "attack:T142:player" in keys:
            e.answer([keys.index("attack:T142:player")])
            foe_attacked = True
        elif d["kind"] == "attack" and d["player"] == 0 \
                and foe_attacked and not attacked \
                and "attack:T1489:T142" in keys:
            e.answer([keys.index("attack:T1489:T142")])
            attacked = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] in ("choose_shields", "choose_cards",
                           "choose_breaker"):
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert foe_attacked and attacked
    assert "T1489" in _defns(e, "graveyard", 0)
    assert len(e.zlist("hand", 0)) == 8
    assert len(e.zlist("graveyard", 0)) == 3   # T1489＋捨てた2枚
