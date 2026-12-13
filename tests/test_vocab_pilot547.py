"""語彙パイロット第547弾: multi_zone_selection 家族。

rejects の pure 2件（dm26ex4-cho018 戦国接続 ギャラクテスト・
シデンシーザー／dm26ex3-008 ジュラ子・リューバー＜LOVEですわ＞）は、
複数ゾーンにまたがる選択が gap とされていたが、selector の zone は
配列指定が正式にサポートされている（defs の selector 検証と
selectors.zones_of。「複数ゾーン指定の from_top」等の処理も既存）。
新規語彙・エンジン変更なし:
- dm26ex4-cho018: CIP「カードを3枚まで、自分の墓地またはマナゾーン
  から手札に戻す」= move {select: {zone: [graveyard, mana], count: 3,
  up_to: true}, to: hand, reason: return}。残りの常在「ディスタスと
  ディスペクターの召喚コストを2少なくする」は cost mod の整数形
  {cost: -2, cost_min: 0} の確立形。
- dm26ex3-008: 攻撃時「相手はバトルゾーンまたはマナゾーンにある自身
  の表向きのカードを合計3枚選び、墓地に置く」= move {select:
  {zone: [bz, mana], owner: opp, chooser: opp, filter: {face_up: true},
  count: 3}, to: graveyard, reason: put}。

proto:
- T1447（シデンシーザー型）/ T1448（ジュラ子型）
- T1449（ディスタス判別役）/ T1450（ディスペクター判別役）
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402

TABLES = load_tables()

FORM_1447 = {
    "id": "T1447", "name": "T1447 シデンシーザー型",
    "types": ["creature"], "civs": ["light", "darkness", "nature"],
    "cost": 8, "power": 14000,
    "races": ["ディスペクター", "ナイト", "サムライ"], "mana": 1,
    "keywords": ["ex_life", "double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"zone": ["graveyard", "mana"], "owner": "you",
                         "count": 3, "up_to": True},
              "to": "hand", "reason": "return"}]},
        {"kind": "static",
         "affects": {"zone": "hand", "owner": "you",
                     "filter": {"types": ["creature"],
                                "races": ["ディスタス", "ディスペクター"]}},
         "mod": {"cost": -2, "cost_min": 0}}],
    "text": "このクリーチャーが出た時、カードを３枚まで、自分の墓地またはマナゾーンから手札に戻す。自分の、ディスタス・クリーチャーとディスペクター・クリーチャーの召喚コストを２少なくする。ただしコストは０以下にならない。",
}

FORM_1448 = {
    "id": "T1448", "name": "T1448 ジュラ子型",
    "types": ["creature"], "civs": ["fire"], "cost": 10,
    "power": 13000, "races": ["アーマード・ドラゴン", "アオハル組"],
    "mana": 1,
    "keywords": ["g_strike", "speed_attacker", "triple_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"zone": ["bz", "mana"], "owner": "opp",
                         "chooser": "opp",
                         "filter": {"face_up": True}, "count": 3},
              "to": "graveyard", "reason": "put"}]}],
    "text": "このクリーチャーが攻撃する時、相手はバトルゾーンまたはマナゾーンにある自身の表向きのカードを合計３枚選び、墓地に置く。",
}


def test_parse_and_skeleton():
    for form in (FORM_1447, FORM_1448):
        d = find(PROTO, form["id"])
        assert d is not None
        assert {k: v for k, v in d.items() if k != "source"} == form
    for cid in ("T1447", "T1448", "T1449", "T1450"):
        parse_card(find(PROTO, cid), TABLES)


def test_pilot547_cip_returns_across_zones():
    """T1447 の CIP: 墓地とマナゾーンの両方から合計3枚まで
    手札に戻せる（墓地2枚＋マナ1枚を選ぶ）。"""
    rules = load_rules()
    e = scenario.build(rules, {
        "p0": {"hand": ["T1447"],
               "mana": ["T1450", "T1445"] + ["T001"] * 7,
               "graveyard": ["T001", "T001"],
               "shield": ["T001"], "deck": ["T001"] * 12},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 12},
        "seed": 83})
    hand0 = len(e.zlist("hand", 0))
    gy0 = len(e.zlist("graveyard", 0))
    mana0 = len(e.zlist("mana", 0))
    moved = 0
    hand_pre = None
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and "play:T1447" in keys:
            e.answer([keys.index("play:T1447")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards":
            hand_pre = len(e.zlist("hand", 0))
            # 墓地の2枚を優先し、残り1枚はマナから選ぶ
            opts = d["options"]
            gy = [i for i, o in enumerate(opts)
                  if o.get("zone") == "graveyard"]
            rest = [i for i, o in enumerate(opts)
                    if o.get("zone") != "graveyard"]
            pick = (gy + rest)[:3]
            moved = len(pick)
            e.answer(pick)
            # 移動の解決だけを確定させる（ターンが進む決定では止める）
            for _ in range(10):
                d2 = e.advance()
                if d2 is None or d2["kind"] in ("main", "charge",
                                                "attack"):
                    break
                k2 = [o["key"] for o in d2["options"]]
                if "pass" in k2:
                    e.answer([k2.index("pass")])
                else:
                    e.answer(list(range(d2.get("min", 0))))
            break
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert moved == 3 and hand_pre is not None
    assert len(e.zlist("hand", 0)) == hand_pre + 3   # 回収で+3
    assert len(e.zlist("graveyard", 0)) == gy0 - 2
    assert len(e.zlist("mana", 0)) == mana0 - 1   # 支払いはタップのみ。回収で1枚離れる


def test_pilot547_cost_reduction_by_race():
    """T1447 在場で、ディスタス（T1449）とディスペクター（T1450）の
    召喚コストが2下がり、対象外（T001）は下がらない。"""
    rules = load_rules()
    e = scenario.build(rules, {
        "p0": {"bz": ["T1447"], "hand": ["T1449", "T1450", "T001"],
               "mana": ["T001"] * 6,
               "shield": ["T001"], "deck": ["T001"] * 12},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 12},
        "seed": 84})
    cost = {}
    for c in e.zlist("hand", 0):
        cost[e.s.cards[c].defn] = e.chars_ro(c)["pay_cost"]
    assert cost["T1449"] == 5 - 2
    assert cost["T1450"] == 4 - 2
    assert cost["T001"] == 2


def test_pilot547_attack_opponent_chooses_across_zones():
    """T1448 の攻撃時: 相手がバトルゾーンとマナゾーンの表向きの
    カードから合計3枚を選び、墓地に置く。"""
    rules = load_rules()
    e = scenario.build(rules, {
        "p0": {"bz": ["T1448"], "shield": ["T001"],
               "deck": ["T001"] * 12},
        "p1": {"bz": ["T001", "T001"], "mana": ["T001", "T001"],
               "shield": ["T001"] * 3, "deck": ["T001"] * 12},
        "seed": 85})
    gy0 = len(e.zlist("graveyard", 1))
    attacked = False
    chose = 0
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" \
                and "attack:T1448:player" in keys:
            e.answer([keys.index("attack:T1448:player")])
            attacked = True
        elif d["kind"] == "choose_cards":
            pick = list(range(min(3, len(d["options"]))))
            chose = len(pick)
            e.answer(pick)
        elif d["kind"] == "declare_strigger":
            e.answer([])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if attacked and chose:
            # 墓地への移動が確定するまで少し進める
            for _ in range(30):
                d2 = e.advance()
                if d2 is None:
                    break
                k2 = [o["key"] for o in d2["options"]]
                if "pass" in k2:
                    e.answer([k2.index("pass")])
                else:
                    e.answer(list(range(d2.get("min", 0))))
            break
    assert attacked and chose == 3
    assert len(e.zlist("graveyard", 1)) == gy0 + 3
