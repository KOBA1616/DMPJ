"""語彙パイロット第477弾: shield_manipulation
（シールドを持ち主の山札に置き直し、新しい
シールドを置く、pure 4件全件）— ドリフト
（確立 op move / shuffle / delayed_trigger の
組み合わせ）。

gap 名 shield_manipulation と partial の注記
「シールドを山札に加える語彙が無い」は古い
記録で、部品はすべて確立済み:
- シールドの選択は move の select
  {zone: shield, owner: any / opp}。
- 「持ち主の山札の一番下に置く」は move
  {to: deck, position: bottom}、「山札に加えて
  シャッフル」は move {to: deck} ＋ shuffle
  {player_from: sh}（player_from は「その変数の
  最初のカードの持ち主の山札をシャッフルする」
  確立形、ops.py の docstring）。
- 「持ち主が自身の山札の上から新しいシールド
  を置く」は move {select: {zone: deck,
  owner_of: sh, from_top: 1}, to: shield}。
  owner_of は selector の確立キー
  （「持ち主の〜」「そのプレイヤーの〜」）。
- 「そのターンの終わりに」は delayed_trigger
  {when: {event: turn_end}} で、生成時に vars を
  捕捉するので owner_of: sh が遅延効果でも
  解決できる（前提検証は本弾の実挙動テスト）。
- 「選んで見る」は choose {select: {...,
  look: true}, as: sh}（第149弾近傍の確立形）。

対象は pure 4件全件（いずれも alias 無し・
全面構築）:
- dmrp07-028 アゲアゲ・マイコー（proto T1305 型）
- dmr18-016 アクア警備員 ラスト（proto T1306 型）
- dmr18-024 雪精 バケラッタ（相手固定の変種）
- dmr19-061 ガチャンコ ミニロボ３号（見る＋
  may の変種）
対象 id は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階
で実測）。

センサス（rejects 1,829件）: pure 1,683件 /
multi 128件 / 空 gaps 18件。在範囲の pure
家族はすべて4件以下。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので scenario.build を直接使う
（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

CYCLE_ANY = [
    {"op": "may",
     "body": [
         {"op": "move",
          "select": {"zone": "shield", "owner": "any", "count": 1},
          "to": "deck", "reason": "put", "position": "bottom",
          "as": "sh"},
         {"op": "move",
          "select": {"zone": "deck", "owner_of": "sh",
                     "from_top": 1, "count": 1},
          "to": "shield", "reason": "put"}]}]

FORM_MAIKO = {
    "id": "dmrp07-028", "name": "アゲアゲ・マイコー",
    "types": ["creature"], "civs": ["nature"],
    "cost": 3, "power": 4000, "races": ["ジョーカーズ"],
    "mana": 1,
    "text": "このクリーチャーがバトルゾーンに出た時、または攻撃する時、いずれかのプレイヤーのシールドゾーンからシールドを１つ選んでもよい。そうしたら、その持ち主はそれを自身の山札の一番下に置き、その後、自身の山札の上から１枚目を裏向きのまま、新しいシールドとしてシールドゾーンに置く。",
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": CYCLE_ANY},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": CYCLE_ANY}]}

FORM_LAST = {
    "id": "dmr18-016", "name": "アクア警備員 ラスト",
    "types": ["creature"], "civs": ["water"],
    "cost": 4, "power": 2000,
    "races": ["リキッド・ピープル閃", "革命軍"],
    "mana": 1,
    "text": "このクリーチャーがバトルゾーンに出た時、カードを１枚引く。その後、いずれかのシールドゾーンからシールドをひとつ選ぶ。そのシールドの持ち主はそれを自身の山札に加えてシャッフルする。そのターンの終わりに、そのプレイヤーは自身の山札の上から１枚を裏向きのまま、新しいシールドとしてシールドゾーンに置く。",
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "draw", "count": 1},
             {"op": "move",
              "select": {"zone": "shield", "owner": "any", "count": 1},
              "to": "deck", "reason": "put", "as": "sh"},
             {"op": "shuffle", "player_from": "sh"},
             {"op": "delayed_trigger",
              "when": {"event": "turn_end"},
              "effect": [
                  {"op": "move",
                   "select": {"zone": "deck", "owner_of": "sh",
                              "from_top": 1, "count": 1},
                   "to": "shield", "reason": "put"}]}]}]}

CYCLE_OPP = [
    {"op": "mana_put",
     "select": {"zone": "deck", "owner": "you", "from_top": 1,
                "count": 1}},
    {"op": "move",
     "select": {"zone": "shield", "owner": "opp", "count": 1},
     "to": "deck", "reason": "put", "position": "bottom", "as": "sh"},
    {"op": "move",
     "select": {"zone": "deck", "owner": "opp", "from_top": 1,
                "count": 1},
     "to": "shield", "reason": "put"}]

FORM_BAKERATTA = {
    "id": "dmr18-024", "name": "雪精 バケラッタ",
    "types": ["creature"], "civs": ["nature"],
    "cost": 5, "power": 3000, "races": ["スノーフェアリー風"],
    "mana": 1,
    "text": "このクリーチャーがバトルゾーンに出た時または攻撃する時、自分の山札の上から１枚目をマナゾーンに置き、相手のシールドをひとつ選ぶ。相手はそのシールドを山札の一番下に置く。その後、相手は自身の山札の上から１枚目を裏向きのまま新しいシールドとしてシールドゾーンに置く。",
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": CYCLE_OPP},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": CYCLE_OPP}]}

FORM_MINIROBO = {
    "id": "dmr19-061", "name": "ガチャンコ ミニロボ３号",
    "types": ["creature"], "civs": ["water"],
    "cost": 3, "power": 3000,
    "races": ["グレートメカオー", "侵略者"],
    "mana": 1,
    "text": "このクリーチャーがバトルゾーンに出た時、相手のシールドをひとつ選んで見る。そのシールドを持ち主の山札の一番下に置かせてもよい。そうしたら、相手は自身の山札の上から１枚目を裏向きのまま、新しいシールドとしてシールドゾーンに置く。",
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "shield", "owner": "opp", "count": 1,
                         "look": True},
              "as": "sh"},
             {"op": "may",
              "body": [
                  {"op": "move", "select": {"ref": "sh"},
                   "to": "deck", "reason": "put",
                   "position": "bottom"},
                  {"op": "move",
                   "select": {"zone": "deck", "owner": "opp",
                              "from_top": 1, "count": 1},
                   "to": "shield", "reason": "put"}]}]}]}

FORMS = {"dmrp07-028": FORM_MAIKO, "dmr18-016": FORM_LAST,
         "dmr18-024": FORM_BAKERATTA, "dmr19-061": FORM_MINIROBO}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _norm(abilities):
    """mana_put は parse で move {to: mana,
    reason: put} に正規化される。"""
    out = copy.deepcopy(abilities)
    for ab in out:
        for op in ab.get("effect", []):
            if op.get("op") == "mana_put":
                op["op"] = "move"
                op["to"] = "mana"
                op["reason"] = "put"
    return out


# ---------- parse / validation ----------

def test_pilot477_proto_parse(rules):
    for tid, form in (("T1305", FORM_MAIKO), ("T1306", FORM_LAST)):
        c = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "abilities"):
            assert c[k] == form[k], (tid, k)
        d = rules.cards[tid]
        assert d.abilities[-len(form["abilities"]):] == \
            _norm(form["abilities"])


def test_pilot477_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            _norm(form["abilities"])


def test_pilot477_invalid_forms():
    bad = copy.deepcopy(FORM_MAIKO)
    bad["abilities"] = [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "move",
                     "select": {"zone": "nowhere", "owner": "any",
                                "count": 1},
                     "to": "deck", "reason": "put"}]}]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_MAIKO)
    bad["abilities"] = [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "move",
                     "select": {"zone": "shield", "owner": "any",
                                "count": 1},
                     "to": "deck", "reason": "put",
                     "position": "middle"}]}]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _drive(e, stop, pick_defn=None, may_yes=True, play=None,
           limit=800):
    """汎用ドライバ。play 指定時は手札からその
    カードを召喚し、choose_cards では pick_defn を
    優先して選ぶ。"""
    played = play is None
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop(e):
            return
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if not played and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            played = True
        elif kind == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if pick_defn is not None
                        and e.s.cards[o["cid"]].defn == pick_defn),
                       None)
            e.answer([hit] if hit is not None
                     else list(range(d.get("min", 0))))
        elif "yes" in keys and may_yes:
            e.answer([keys.index("yes")])
        elif "no" in keys and not may_yes:
            e.answer([keys.index("no")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot477_maiko_cycles_opponent_shield(rules):
    """相手のシールドを選ぶと、そのシールドは
    相手の山札の一番下に置かれ、相手は山札の上
    から新しいシールドを置く（枚数は不変）。"""
    e = _build(rules,
               {"hand": ["T1305"], "mana": ["T001"] * 3,
                "deck": ["T001"] * 15},
               {"shield": ["T068"] + ["T001"] * 4,
                "deck": ["T001"] * 15})
    _drive(e, play="T1305", pick_defn="T068",
           stop=lambda e: _defns(e, "deck", 1)
           and _defns(e, "deck", 1)[-1] == "T068")
    assert _defns(e, "deck", 1)[-1] == "T068"     # 山札の一番下
    assert len(_defns(e, "shield", 1)) == 5       # 補充済み
    assert "T068" not in _defns(e, "shield", 1)


def test_pilot477_maiko_cycles_own_shield(rules):
    """自分のシールドを選んだ場合は自分の山札の
    一番下に置かれ、自分が補充する（owner_of の
    判別）。"""
    e = _build(rules,
               {"hand": ["T1305"], "mana": ["T001"] * 3,
                "shield": ["T068"] + ["T001"] * 4,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1305", pick_defn="T068",
           stop=lambda e: _defns(e, "deck", 0)
           and _defns(e, "deck", 0)[-1] == "T068")
    assert _defns(e, "deck", 0)[-1] == "T068"
    assert len(_defns(e, "shield", 0)) == 5
    assert len(_defns(e, "shield", 1)) == 5       # 相手は不変


def test_pilot477_maiko_decline(rules):
    """「選んでもよい」ので断れば何も起きない。"""
    e = _build(rules,
               {"hand": ["T1305"], "mana": ["T001"] * 3,
                "shield": ["T068"] + ["T001"] * 4,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1305", may_yes=False,
           stop=lambda e: e.s.turn >= 2)
    assert "T068" in _defns(e, "shield", 0)
    assert "T068" not in _defns(e, "deck", 0)


def test_pilot477_last_delayed_new_shield(rules):
    """ラスト: 1ドロー→相手のシールドは相手の
    山札に加わり（シールドはその場で減る）、
    そのターンの終わりに相手が新しいシールド
    を置く（delayed_trigger の vars 捕捉で
    owner_of: sh が解決できることの検証）。"""
    e = _build(rules,
               {"hand": ["T1306"], "mana": ["T003"] * 4,
                "bz": ["T001"], "deck": ["T001"] * 15},
               {"shield": ["T068"] + ["T001"] * 4,
                "deck": ["T001"] * 15})
    hand0 = len(_defns(e, "hand", 0))
    # 判断点を1つずつ進め、選んだ直後の同じターン内の
    # 判断点（攻撃フェイズ）でシールド枚数を観測する。
    played = False
    mid_shield = None
    for _ in range(200):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if "T068" in _defns(e, "deck", 1) and d["kind"] == "attack":
            mid_shield = len(_defns(e, "shield", 1))
            break
        if not played and d["kind"] == "main" \
                and "play:T1306" in keys:
            e.answer([keys.index("play:T1306")])
            played = True
        elif d["kind"] == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if e.s.cards[o["cid"]].defn == "T068"), None)
            e.answer([hit] if hit is not None
                     else list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "T068" in _defns(e, "deck", 1)         # 山札に加わった
    assert len(_defns(e, "hand", 0)) == hand0     # 召喚-1＋ドロー1
    assert mid_shield == 4                        # 同じターン内は未補充
    _drive(e, stop=lambda e: e.s.turn >= 2
           or len(_defns(e, "shield", 1)) == 5)
    assert len(_defns(e, "shield", 1)) == 5       # ターン終わりに補充
