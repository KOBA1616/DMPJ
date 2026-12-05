"""第635弾 trigger_when_battling（「このクリーチャーがバトルする時」）の語彙パイロット。

T1560 レインバレル型（水/自然・コスト4・パワー4000・サイバー・ウイルス／ミステリー・トーテム）:
- 「バトルする時」は event: battle ではなく battle_start の2誘発で表す。event: battle は
  _apply_one が ValueError を上げる上、battle レコード自体が発行されないため不発（17件の
  登録済み event: battle 誘発はすべて死んでいる。第648弾の dm24rp4-065 / dm28-060 の確立形。
  subject: self＝攻撃側、opponent: self＝防御側）。battle_start は battle_run の前に
  発火するため、end_of_turn の modify はバトルのパワー計算に間に合う。
- 表向きにした多色カードの枚数によるパワー上昇は、CE の mod 内の count: {ref: var} では
  表せない。継続的効果の mod は _chars_calc で対象カード基準の env_self＝{you, self} で
  数えられ、vars が無いため {ref: seen} は 0 になる（_bake_refs は {ref:} を焼かず、
  {var:} は焼かれて裸の int になり count_of が壊れる。実測で _bake_refs の挙動を確認）。
  そのため解決時の op: if（cond は効果の env で評価される）で ==2 → +8000／==1 → +4000
  の2分岐で表す。dm24-028・promoy10-041 等の count: {ref: var} 形は chars 時に 0 に
  なる疑いがあり、本弾では採用しない（既存登録の再精査は別途）。
- reveal_until {filter: {}, count: 2} は上から2枚を表向きにする確立形（dm23rp1-071）。
- move {to: deck, position: top, order: choose} は第619弾の確立形（異なる defn が2種
  以上の時だけ order_cards の諮問が出る）。
- 山札の指定は scenario の仕様で実際の上からとは逆順になる（第603弾）。攻撃側の試験では
  自分のターン2開始時のドローで上1枚が引かれるため、捨て札分の1枚を上に積んでおく。
- パワーの読み取り: order_cards が出る場合はその諮問時点で読める（CE 適用済み）。
  同名2枚で諮問が出ない場合は、攻撃回答後に自ターン内の決定が無く（攻撃可能な
  クリーチャーが無ければ attack 決定も省略される）、次の決定は相手ターンで CE が
  切れているため、パワーではなくバトルの勝敗で判定する（相手の強さで分岐:
  9000 には +8000 の時だけ勝ち、6000 には +4000 以上で勝ち、+0 では負ける）。

試験用カード: T001（自然・コスト2・パワー2000＝単色の山札役／相手クリーチャー役）、
T030（光/水・コスト2・パワー2000＝多色の山札役）、T933（光・コスト9・パワー9000・
能力なし＝強さ判定の相手役）、T1139（自然・コスト5・パワー6000・能力なし＝同）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent

TABLES = load_tables()

EFFECT_1560 = [
    {"op": "reveal_until", "filter": {}, "count": 2, "as": "seen"},
    {"op": "if",
     "cond": {"cmp": [{"count": {"ref": "seen",
                                 "filter": {"multicolor": True}}}, "==", 2]},
     "then": [{"op": "modify", "select": {"ref": "self"},
               "mod": {"power": 8000}, "duration": "end_of_turn"}]},
    {"op": "if",
     "cond": {"cmp": [{"count": {"ref": "seen",
                                 "filter": {"multicolor": True}}}, "==", 1]},
     "then": [{"op": "modify", "select": {"ref": "self"},
               "mod": {"power": 4000}, "duration": "end_of_turn"}]},
    {"op": "move", "select": {"ref": "seen"}, "to": "deck",
     "position": "top", "order": "choose", "reason": "put"},
]

FORM_1560 = {
    "id": "T1560", "name": "レインバレル型",
    "types": ["creature"], "civs": ["water", "nature"],
    "cost": 4, "power": 4000,
    "races": ["サイバー・ウイルス", "ミステリー・トーテム"], "mana": 1,
    "text": ("マナゾーンに置く時、このカードはタップして置く。\n"
             "このクリーチャーがバトルする時、自分の山札の上から２枚を表向きにする。そのターン、このクリーチャーのパワーは、表向きにしたカードの中の多色カード１枚につき、+4000される。その後、表向きにしたカードを好きな順序で自分の山札の上に戻す。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "battle_start", "subject": "self"},
         "effect": EFFECT_1560},
        {"kind": "trigger",
         "when": {"event": "battle_start", "opponent": "self"},
         "effect": EFFECT_1560},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot635_parse_and_skeleton():
    d = find(PROTO, "T1560")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1560
    parse_card(d, TABLES)


def test_pilot635_form_matches_json_schema():
    import copy
    import json
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1560)))
    assert not errs, [str(e)[:200] for e in errs]


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _setup_battle(rules, deck, opp="T001"):
    return setup(rules,
                 {"bz": ["T1560"], "deck": deck, "shield": ["T001"] * 5},
                 {"bz": [opp], "shield": ["T001"] * 5},
                 filler="T001", deck_size=20)


def _drive(rules, deck, opp="T001", attacker_side=True):
    """T1560 のバトルを1回行い、誘発解決後のパワー（読めた場合）とバトル結果を返す。

    attacker_side=True: 自ターン1は攻撃をパス、相手ターン1に相手クリーチャーが自分を
    攻撃してタップし、自ターン2（開始時ドローで上1枚を引く）に T1560 で相手クリーチャー
    を攻撃。attacker_side=False: 自ターン1に T1560 で相手プレイヤーを攻撃してタップ
    させ、相手ターン1に相手クリーチャーがタップ状態の T1560 を攻撃（防御側の誘発）。
    deck の指定は実際の山札の逆順（第603弾）。戻り値は (e, power_at, saw_order,
    order_keys) で、諮問が出ない場合は power_at は None（勝敗で判定する）。"""
    e = _setup_battle(rules, deck, opp)
    t1560 = next(c for c in e.zlist("bz", 0)
                 if e.s.cards[c].defn == "T1560")
    power_at = None
    saw_order = False
    order_keys = []
    # 0: 自ターン1 / 1: 相手ターン1 / 2: 自ターン2の攻撃後
    phase = 0
    attacked = False  # T1560 のバトルになる攻撃に回答済み（この後で CE が適用される）
    for _ in range(200):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if attacked and (opp in _defns(e, "graveyard", 1)
                         or "T1560" in _defns(e, "graveyard", 0)):
            return e, power_at, saw_order, order_keys
        if attacked and power_at is None:
            # 攻撃回答後の最初の決定: order_cards が無くてもこの時点で CE は適用済み
            # （ただし自ターン内の決定が無ければ相手ターンで CE が切れており、ここで
            # 読む値は 4000 に戻っている。諮問が出ない場合は勝敗で判定する）
            power_at = e.chars_ro(t1560)["power"]
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "order_cards":
            saw_order = True
            order_keys = keys
            power_at = e.chars_ro(t1560)["power"]
            e.answer(list(range(d["min"])))
        elif kind == "attack" and d["player"] == 0:
            if phase == 0 and not attacker_side:
                assert "attack:T1560:player" in keys, keys
                e.answer([keys.index("attack:T1560:player")])
                phase = 1
            elif phase == 0 and attacker_side:
                assert "pass" in keys, keys
                e.answer([keys.index("pass")])
                phase = 1
            elif phase == 2:
                assert f"attack:T1560:{opp}" in keys, keys
                e.answer([keys.index(f"attack:T1560:{opp}")])
                attacked = True
            else:
                e.answer([keys.index("pass")] if "pass" in keys
                         else list(range(d["min"])))
        elif kind == "attack" and d["player"] == 1:
            if attacker_side:
                assert f"attack:{opp}:player" in keys, keys
                e.answer([keys.index(f"attack:{opp}:player")])
                phase = 2
            else:
                assert f"attack:{opp}:T1560" in keys, keys
                e.answer([keys.index(f"attack:{opp}:T1560")])
                phase = 2
                attacked = True
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("バトルの解決を確認できなかった")


def test_pilot635_attacker_one_multicolor(rules):
    """攻撃側: 捲った2枚が多色1枚＋単色1枚なら +4000（8000）。順序の諮問が出る。
    自ターン2のドローで上1枚（T001）を引くため、指定は [T001, T030, T001]（実際の
    上からは T001 / T030 / T001）。"""
    e, power, saw_order, order_keys = _drive(
        rules, ["T001", "T030", "T001"], attacker_side=True)
    assert saw_order
    assert sorted(k.split(":")[1] for k in order_keys) == ["T001", "T030"]
    assert power == 8000
    assert "T001" in _defns(e, "graveyard", 1)
    assert "T1560" in _defns(e, "bz", 0)
    assert sorted(_defns(e, "deck", 0)[:2]) == ["T001", "T030"]


def test_pilot635_attacker_two_multicolor(rules):
    """攻撃側: 捲った2枚が多色2枚なら +8000（12000）。同名2枚のため順序の諮問は出ず、
    攻撃回答後に自ターン内の決定が無いためパワーは直接読めない。代わりに勝敗で判定:
    相手 T933（9000）には 12000 なら勝ち、8000 以下なら負ける。"""
    e, power, saw_order, _ = _drive(
        rules, ["T030", "T030", "T001"], opp="T933", attacker_side=True)
    assert not saw_order
    assert power is None  # 諮問が出ないため CE 有効中の読み取り機会が無い
    assert "T933" in _defns(e, "graveyard", 1)
    assert "T1560" in _defns(e, "bz", 0)
    assert sorted(_defns(e, "deck", 0)[:2]) == ["T030", "T030"]


def test_pilot635_attacker_no_multicolor(rules):
    """攻撃側: 捲った2枚が単色2枚なら +0（4000のまま）。同名2枚のため順序の諮問は
    出ない。勝敗で判定: 相手 T1139（6000）には 4000 では負けて T1560 が破壊される。"""
    e, power, saw_order, _ = _drive(
        rules, ["T001", "T001", "T001"], opp="T1139", attacker_side=True)
    assert not saw_order
    assert power is None  # 諮問が出ないため CE 有効中の読み取り機会が無い
    assert "T1560" in _defns(e, "graveyard", 0)
    assert "T1139" in _defns(e, "bz", 1)


def test_pilot635_defender_one_multicolor(rules):
    """防御側: 相手の攻撃で T1560 がバトルする時も誘発する。多色1枚なら +4000。
    ドロー前のため指定は [T001, T030]（実際の上からは T030 / T001）。"""
    e, power, saw_order, order_keys = _drive(
        rules, ["T001", "T030"], attacker_side=False)
    assert saw_order
    assert sorted(k.split(":")[1] for k in order_keys) == ["T001", "T030"]
    assert power == 8000
    assert "T001" in _defns(e, "graveyard", 1)
    assert "T1560" in _defns(e, "bz", 0)
    # 戻した2枚は山札の上にあったが、復帰点は自ターン2開始時のドロー後で
    # 上の T030 を引いている（手札に T030、山札の上は残りの T001）。
    assert "T030" in _defns(e, "hand", 0)
    assert _defns(e, "deck", 0)[0] == "T001"
