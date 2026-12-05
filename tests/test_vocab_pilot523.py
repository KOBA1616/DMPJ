"""語彙パイロット第523弾: player_attack_protection
（「自分は相手のパワーX以下のクリーチャーに攻撃されない」、
pure 2件）。

不足は「プレイヤー自身への攻撃制限を、期限つきの継続的効果
として表す形」が無かったこと。既存部品の組み合わせで足りる:

- 攻撃側クリーチャー全体への modify {deny: [attack_player]}
  を dynamic: true でクラス全体に及ぼし、duration:
  until_next_own_turn_start を付ける（登録先例
  dm25ex1-mc001 の dynamic deny 形）。プレイヤーへの攻撃
  だけを奪い、クリーチャーへの攻撃は奪わない。
- バラギアラ型: 閾値はリテラル（power_le: 6000）。
  誘発は battle_win（第499弾の確立形）。
- 首領竜型: 閾値は「このクリーチャーより小さい」=
  power_le: {sum: [{power_of: {ref: self}}, -1]}
  （第116弾のイディオム）。ただし dynamic の範囲フィルタは
  特性計算のたびに env なしで照合されるため、算術式は
  _bake_refs では参照だけが焼かれて辞書のまま残り、
  filter_match が数値と比較できなかった。本弾でエンジン
  変更: op_modify の dynamic 分岐で、FILTER_EXPR_KEYS の
  式値を生成時点の env で畳んでから格納する（参照式の
  ベイクと同じ「生成時固定」の意味論。第263弾の
  {cost_of: 変数} ベイクの一般化）。

proto:
- T1400（バラギアラ型）
- T1401（首領竜型）
"""
import copy
import json
from pathlib import Path

import pytest

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()

FORM_1400 = {
    "id": "T1400", "name": "バラギアラ型",
    "types": ["creature"], "civs": ["nature"], "cost": 9,
    "power": 17000,
    "races": ["マスター・ハザード", "グランセクト", "レクスターズ"],
    "mana": 1,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "battle_win", "subject": "self"},
         "effect": [
             {"op": "modify",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "power_le": 6000},
                         "count": "all"},
              "mod": {"deny": ["attack_player"]},
              "duration": "until_next_own_turn_start",
              "dynamic": True}]},
    ],
    "text": ("このクリーチャーがバトルに勝った時、次の自分のターンのはじめまで、"
             "自分は相手のパワー6000以下のクリーチャーに攻撃されない。"),
}

FORM_1401 = {
    "id": "T1401", "name": "首領竜型",
    "types": ["creature"], "civs": ["nature"], "cost": 8,
    "power": 9000, "races": ["ジャイアント・ドラゴン"],
    "mana": 1,
    "keywords": ["world_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "power_le": {"sum": [
                                        {"power_of": {"ref": "self"}}, -1]}},
                         "count": "all"},
              "mod": {"deny": ["attack_player"]},
              "duration": "until_next_own_turn_start",
              "dynamic": True}]},
        {"kind": "trigger",
         "when": {"event": "block", "attacker": "self"},
         "effect": [{"op": "break", "count": 3}]},
        {"kind": "replace", "optional": True,
         "when": {"event": "move", "from": "bz", "subject": "self"},
         "instead": [
             {"op": "move",
              "select": {"zone": "mana", "owner": "you", "count": 4},
              "to": "graveyard", "reason": "put"}]},
    ],
    "text": ("ワールド・ブレイカー\n"
             "このクリーチャーが出た時、次の自分のターンのはじめまで、"
             "自分はこのクリーチャーよりパワーが小さいクリーチャーに攻撃されない。\n"
             "このクリーチャーがブロックされた時、このクリーチャーは相手のシールドを３つブレイクする。\n"
             "このクリーチャーが離れる時、かわりにカードを４枚、自分のマナゾーンから墓地に置いてもよい。"),
}


def test_parse_and_skeleton_1400():
    d = find(PROTO, "T1400")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1400


def test_parse_and_skeleton_1401():
    d = find(PROTO, "T1401")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1401


def test_pilot523_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1400, FORM_1401):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot523_invalid_forms():
    bad = copy.deepcopy(FORM_1400)
    bad["abilities"][0]["effect"][0]["mod"] = {"deny": ["fly_away"]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1401)
    bad["abilities"][0]["effect"][0]["select"]["filter"]["power_le"] = \
        {"bogus_expr": 1}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _keys(d):
    return [o["key"] for o in d["options"]]


def _drive(e, plan=None, limit=800, stop=None):
    plan = plan or {}
    seen = plan.setdefault("_seen", {})
    for _ in range(limit):
        if e.s.result is not None:
            return
        if stop is not None and stop(e):
            return
        d = e.advance()
        if d is None:
            return
        keys = _keys(d)
        kind = d["kind"]
        pl = d.get("player")
        if kind == "attack":
            seen.setdefault("attack_options", []).append((pl, list(keys)))
        if kind == "main" and plan.get("play") \
                and pl == plan.get("play_player", 0) \
                and f"play:{plan['play']}" in keys:
            e.answer([keys.index(f"play:{plan['play']}")])
        elif kind == "attack" and plan.get("attacks", {}).get(pl) in keys:
            e.answer([keys.index(plan["attacks"][pl])])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "block":
            hit = next((i for i, k in enumerate(keys)
                        if plan.get("block")
                        and (k.startswith(f"block:{plan['block']}")
                             or k.startswith(f"bz:{plan['block']}"))), None)
            if hit is not None:
                e.answer([hit])
            elif "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if plan.get("pick")
                        and e.s.cards[o["cid"]].defn == plan["pick"]), None)
            e.answer([hit] if hit is not None
                     else list(range(d.get("min", 0))))
        elif kind == "choose_replacement":
            if plan.get("replace"):
                hit = next((i for i, k in enumerate(keys)
                            if k.startswith("replace:")), None)
                e.answer([hit] if hit is not None else [0])
            elif "decline" in keys:
                e.answer([keys.index("decline")])
            else:
                e.answer([0])
        elif kind == "yes_no":
            want = "yes" if plan.get("yes") else "no"
            e.answer([keys.index(want)] if want in keys else [0])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive limit exceeded")


def _attack_options_for(seen, player, nth=0):
    got = [ks for pl, ks in seen.get("attack_options", []) if pl == player]
    return got[nth] if len(got) > nth else []


def test_golf_cip_protection_and_baked_threshold(rules):
    """首領竜型: 出た時の dynamic modify が、パワー9000未満の
    相手クリーチャーのプレイヤー攻撃だけを奪う。同パワー・
    大きいパワーは攻撃できる。式の閾値は生成時に 8999 へ
    畳まれる（エンジン変更の単体確認）。"""
    e = setup(rules,
              {"hand": ["T1401"], "mana": ["T001"] * 8},
              {"bz": ["T068", "T774", "T142"]})
    plan = {"play": "T1401"}
    _drive(e, plan, stop=lambda e: any(
        pl == 1 for pl, _ in plan["_seen"].get("attack_options", [])))
    keys = _attack_options_for(plan["_seen"], 1)
    assert "attack:T068:player" not in keys      # 5000 < 9000
    assert "attack:T774:player" in keys          # 9000 = 同パワーは可
    assert "attack:T142:player" in keys          # 13000 > 9000
    ces = [ce for ce in e.s.continuous
           if ce.get("filter")
           and ce["mod"].get("deny") == ["attack_player"]]
    assert len(ces) == 1
    assert ces[0]["filter"]["filter"]["power_le"] == 8999


def test_golf_protection_expires_at_next_own_turn(rules):
    """期限: 次の自分のターンのはじめに切れる（相手の2回目の
    攻撃ステップではパワー5000でもプレイヤーを攻撃できる）。
    判別役を3体置くのは、保護中に選択肢が pass だけになる
    攻撃決定は提示自体が省略されるため。"""
    e = setup(rules,
              {"hand": ["T1401"], "mana": ["T001"] * 8},
              {"bz": ["T068", "T774", "T142"]})
    plan = {"play": "T1401"}
    _drive(e, plan, stop=lambda e: len(
        [1 for pl, _ in plan["_seen"].get("attack_options", [])
         if pl == 1]) >= 2)
    first = _attack_options_for(plan["_seen"], 1, 0)
    second = _attack_options_for(plan["_seen"], 1, 1)
    assert "attack:T068:player" not in first
    assert "attack:T068:player" in second


def test_golf_dynamic_covers_latecomer(rules):
    """dynamic: 効果生成の後で出たクリーチャー（スピード
    アタッカー、パワー2000）にも及ぶ。"""
    e = setup(rules,
              {"hand": ["T1401"], "mana": ["T001"] * 8},
              {"hand": ["T1090"], "mana": ["T277", "T277"],
               "bz": ["T142"]})
    plan = {"play": "T1401", "play_player": 0}
    # 相手のメインで T1090 を出させてから攻撃ステップを見る
    plan2 = dict(plan)
    seen2 = plan2.setdefault("_seen", {})
    for _ in range(800):
        if any(pl == 1 for pl, _ in seen2.get("attack_options", [])):
            break
        d = e.advance()
        assert d is not None
        keys = _keys(d)
        kind = d["kind"]
        pl = d.get("player")
        if kind == "attack":
            seen2.setdefault("attack_options", []).append((pl, list(keys)))
        if kind == "main" and pl == 0 and "play:T1401" in keys:
            e.answer([keys.index("play:T1401")])
        elif kind == "main" and pl == 1 and "play:T1090" in keys:
            e.answer([keys.index("play:T1090")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    keys = _attack_options_for(seen2, 1)
    assert "attack:T1090:player" not in keys     # 後から出ても及ぶ
    assert "attack:T142:player" in keys


def test_baragiara_battle_win_protection(rules):
    """バラギアラ型: バトルに勝った後に保護が生成され、
    パワー6000以下の相手はプレイヤーを攻撃できない
    （7000以上はできる、の対照として T142 を置く）。"""
    e = setup(rules,
              {"bz": ["T1400"]},
              {"bz": ["T004", "T068", "T142"],
               "shield": ["T001", "T001"]})
    plan = {"attacks": {0: "attack:T1400:player"}, "block": "T004"}
    _drive(e, plan, stop=lambda e: any(
        pl == 1 for pl, _ in plan["_seen"].get("attack_options", [])))
    keys = _attack_options_for(plan["_seen"], 1)
    assert "attack:T068:player" not in keys      # 5000 <= 6000
    assert "attack:T142:player" in keys          # 13000 > 6000


def test_golf_blocked_breaks_three(rules):
    """首領竜型: ブロックされた時、相手のシールドを3つ
    ブレイクする（ブロックされたので通常のブレイクは無い）。"""
    e = setup(rules,
              {"bz": ["T1401"]},
              {"bz": ["T004"],
               "shield": ["T001"] * 5})
    plan = {"attacks": {0: "attack:T1401:player"}, "block": "T004"}
    _drive(e, plan, stop=lambda e: len(e.zlist("shield", 1)) == 2)
    assert len(e.zlist("shield", 1)) == 2


def test_golf_leave_replacement(rules):
    """首領竜型: 破壊される代わりにマナ4枚を墓地に置くと
    離れない。"""
    e = setup(rules,
              {"bz": ["T1401"], "mana": ["T001"] * 4},
              {"hand": ["T710"], "mana": ["T277"]})
    plan = {"play": "T710", "play_player": 1, "pick": "T1401",
            "replace": True}
    _drive(e, plan, stop=lambda e: len(e.zlist("graveyard", 0)) >= 4)
    assert any(e.s.cards[c].defn == "T1401" for c in e.bz_tops(0))
    assert len(e.zlist("mana", 0)) == 0
    assert len(e.zlist("graveyard", 0)) == 4


def test_golf_leave_replacement_declined(rules):
    """対照: 置換を断れば通常どおり墓地に置かれる。"""
    e = setup(rules,
              {"bz": ["T1401"], "mana": ["T001"] * 4},
              {"hand": ["T710"], "mana": ["T277"]})
    plan = {"play": "T710", "play_player": 1, "pick": "T1401"}
    _drive(e, plan, stop=lambda e: any(
        e.s.cards[c].defn == "T1401" for c in e.zlist("graveyard", 0)))
    assert any(e.s.cards[c].defn == "T1401"
               for c in e.zlist("graveyard", 0))
    assert len(e.zlist("mana", 0)) == 4
