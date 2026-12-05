"""語彙パイロット第547弾の実カード parse テスト（ラウンド581で登録）。

multi_zone_selection 家族2件:
- dm26ex4-cho018 戦国接続 ギャラクテスト・シデンシーザー: CIP で墓地
  またはマナゾーンから3枚まで手札に戻す（zone 配列指定）＋ディスタスと
  ディスペクターの召喚コスト軽減
- dm26ex3-008 ジュラ子・リューバー＜LOVEですわ＞: 攻撃時、相手が
  バトルゾーンまたはマナゾーンの表向きのカードを合計3枚選び墓地に置く
実挙動は full_rules で実カード同士で固定する。コスト軽減の実挙動は
proto 形テスト（T1447＋判別役 T1449/T1450）で固定済み。
"""
from pathlib import Path

from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_CHO018 = {
    "id": "dm26ex4-cho018", "name": "戦国接続 ギャラクテスト・シデンシーザー",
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
    "text": "EXライフ\nW・ブレイカー\nこのクリーチャーが出た時、カードを３枚まで、自分の墓地またはマナゾーンから手札に戻す。\n自分の、ディスタス・クリーチャーとディスペクター・クリーチャーの召喚コストを２少なくする。ただしコストは０以下にならない。",
}

FORM_EX3008 = {
    "id": "dm26ex3-008", "name": "ジュラ子・リューバー＜LOVEですわ＞",
    "types": ["creature"], "civs": ["fire"], "cost": 10, "power": 13000,
    "races": ["アーマード・ドラゴン", "アオハル組"], "mana": 1,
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
    "text": "{GS} G・ストライク\nスピードアタッカー\nT・ブレイカー\nこのクリーチャーが攻撃する時、相手はバトルゾーンまたはマナゾーンにある自身の表向きのカードを合計３枚選び、墓地に置く。",
}


def test_cho018_registered_form():
    d = find(CONV, "dm26ex4-cho018")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_CHO018
    assert d["source"]["aliases"] == ["dmrp20-s09"]


def test_ex3008_registered_form():
    d = find(CONV, "dm26ex3-008")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_EX3008
    assert d["source"]["aliases"] == ["dm26ex3-sec003",
                                      "dm26ex3-sec003cho"]


def test_cho018_cip_returns_across_zones():
    """実カードのシデンシーザーの CIP で、墓地の実カード2枚と
    マナゾーンの1枚を手札に戻せる。"""
    e = setup(full_rules(),
              {"hand": ["dm26ex4-cho018"],
               "mana": ["dm10-052", "dm24ex4-006", "T001", "T001", "T001",
                        "T001", "T001", "T001"],
               "graveyard": ["dm24ex3-tf44", "dm24ex3-tf44"],
               "shield": ["T001"]},
              {"shield": ["T001"] * 3}, deck_size=40)
    gy0 = len(e.zlist("graveyard", 0))
    moved = 0
    hand_pre = None
    for _ in range(900):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and e.s.active == 0 \
                and "play:dm26ex4-cho018" in keys:
            e.answer([keys.index("play:dm26ex4-cho018")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards":
            hand_pre = len(e.zlist("hand", 0))
            opts = d["options"]
            gy = [i for i, o in enumerate(opts)
                  if o.get("zone") == "graveyard"]
            rest = [i for i, o in enumerate(opts)
                    if o.get("zone") != "graveyard"]
            pick = (gy + rest)[:3]
            moved = len(pick)
            e.answer(pick)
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
    assert len(e.zlist("hand", 0)) == hand_pre + 3
    assert len(e.zlist("graveyard", 0)) == gy0 - 2


def test_ex3008_attack_opponent_sacrifices_across_zones():
    """実カードのジュラ子が攻撃する時、相手は自身のバトルゾーンと
    マナゾーンの表向きのカードから合計3枚を選び、墓地に置く。"""
    e = setup(full_rules(),
              {"bz": ["dm26ex3-008"], "shield": ["T001"]},
              {"bz": ["dm24ex3-tf44", "dm24ex3-tf44"],
               "mana": ["dm24ex3-tf44", "dm24ex3-tf44"],
               "shield": ["T001"] * 3}, deck_size=40)
    gy0 = len(e.zlist("graveyard", 1))
    attacked = False
    chose = 0
    for _ in range(900):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" \
                and "attack:dm26ex3-008:player" in keys:
            e.answer([keys.index("attack:dm26ex3-008:player")])
            attacked = True
        elif d["kind"] == "choose_cards" and attacked:
            pick = list(range(min(3, len(d["options"]))))
            chose = len(pick)
            e.answer(pick)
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
        elif d["kind"] == "declare_strigger":
            e.answer([])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert attacked and chose == 3
    assert len(e.zlist("graveyard", 1)) == gy0 + 3
