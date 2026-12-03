"""語彙パイロット第496弾:
during_attack_restriction（攻撃中、相手は
クリーチャーを出せない、pure 2件全件）
— ドリフト（攻撃誘発の modify
deny enter_bz ＋ duration during_attack）。

gap 名 during_attack_restriction と
partial の注記「攻撃中の間だけ効く制限を
付ける語彙が無い」は古い記録で、部品は
すべて確立済み:

- 「このクリーチャーのアタック中、相手は
  クリーチャーをバトルゾーンに出せない」は
  攻撃誘発の modify {select: {zone: hand,
  owner: opp, filter: {types: [creature]}},
  mod: {deny: [enter_bz]}, duration:
  during_attack}（登録済み dmex13-064
  暴突の虹幻の呪文版 deny cast と同形で、
  対象をクリーチャーの enter_bz に替えた
  もの。第479弾の記録参照）。
- メテヲシャワァのコスト上限「自分の
  手札の枚数以下のコスト」は filter の
  cost_le に手札枚数の count 式を渡す
  確立形（登録済み dm23ex2-055 の
  マナ枚数版と同形）。
- タイマンの「バトル中、このクリーチャーの
  パワーを+8000する」は static
  {affects: self, mod: {battle_power:
  {amount: 8000}}}（登録済み dm24rp2-068
  ブレイズザウルスと同形、only は付けない）。

対象は pure 2件全件:
- dmr18-008 メガ・タイマン・ドラゴン
  （proto T1351 型、alias 無し）
- dmex19-m6 メテヲシャワァ・ヲヲロラシアタァ
  （proto T1352 型、alias dmrp15-km2 は
  独立行なし）
対象 id は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml /
proto.yaml / converted.yaml のいずれにも
未登録（選定段階で実測）。

センサス（rejects 1,783件）: pure
1,637件 / multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の
作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

TEXT_T = ("W・ブレイカーバトル中、このクリーチャーのパワーを+8000する。"
          "このクリーチャーのアタック中、相手はクリーチャーをバトルゾーンに出せない。")
TEXT_M = ("ビビッドロー [wf05]（自分のターン中、攻撃の前にこのクリーチャーをドローした時、表向きにしてもよい。そうしたら、このターンこのクリーチャーを[wf05]支払って召喚してもよい）\n"
          "スピードアタッカー\n"
          "T・ブレイカー\n"
          "このクリーチャーが出た時、カードを３枚引く。\n"
          "このクリーチャーは、ブロックされない。\n"
          "このクリーチャーの攻撃中、自分の手札の枚数以下のコストを持つクリーチャーを、相手は出せない。")

FORM_TAIMAN = {
    "id": "dmr18-008", "name": "メガ・タイマン・ドラゴン",
    "types": ["creature"], "civs": ["fire"],
    "cost": 7, "power": 8000,
    "races": ["メガ・コマンド・ドラゴン", "革命軍"],
    "mana": 1, "text": TEXT_T,
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"battle_power": {"amount": 8000}}},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "modify",
              "select": {"zone": "hand", "owner": "opp",
                         "filter": {"types": ["creature"]}},
              "mod": {"deny": ["enter_bz"]},
              "duration": "during_attack"}]}]}

FORM_METEO = {
    "id": "dmex19-m6", "name": "メテヲシャワァ・ヲヲロラシアタァ",
    "types": ["creature"], "civs": ["water", "fire"],
    "cost": 7, "power": 12000,
    "races": ["フェニックス", "美孔麗王国"],
    "mana": 1, "text": TEXT_M,
    "vividraw": {"cost": 5, "civs": ["water", "fire"]},
    "keywords": ["speed_attacker", "triple_breaker", "unblockable"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "draw", "count": 3}]},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "modify",
              "select": {"zone": "hand", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "cost_le": {"count": {
                                        "zone": "hand",
                                        "owner": "you"}}}},
              "mod": {"deny": ["enter_bz"]},
              "duration": "during_attack"}]}]}

FORMS = {"dmr18-008": FORM_TAIMAN, "dmex19-m6": FORM_METEO}
PROTO_OF = {"dmr18-008": "T1351", "dmex19-m6": "T1352"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _drive(e, play=None, stop=None, limit=1200):
    played = False
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            return
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if play and not played and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            played = True
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            return
    raise AssertionError("limit reached")


def _attack_until_block(e, attacker, check):
    """attacker（defn）がプレイヤーを攻撃し、
    ブロック決定の時点で check(e) を呼ぶ。"""
    done = {}
    for _ in range(1200):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "attack" and not done.get("attacked") \
                and f"attack:{attacker}:player" in keys:
            e.answer([keys.index(f"attack:{attacker}:player")])
            done["attacked"] = True
        elif "no_block" in keys and done.get("attacked") \
                and not done.get("checked"):
            check(e)
            done["checked"] = True
            e.answer([keys.index("no_block")])
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
        if done.get("checked") and e.s.result is not None:
            break
    assert done.get("attacked"), "attack not declared"
    assert done.get("checked"), "block decision not reached"


def _hand_cid(e, player, defn):
    return next(c for c in e.zlist("hand", player)
                if e.s.cards[c].defn == defn)


# ---------- parse / validation ----------

def test_pilot496_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords",
                  "abilities", "vividraw"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]
        if "vividraw" in form:
            assert d.vividraw is not None


def test_pilot496_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot496_invalid_forms():
    bad = copy.deepcopy(FORM_TAIMAN)
    bad["abilities"][1]["effect"][0]["duration"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_METEO)
    bad["abilities"][1]["effect"][0]["select"]["filter"][
        "cost_le"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot496_taiman_battle_power(rules):
    """タイマン型: バトル中パワー+8000。
    素のパワー8000では負ける相手
    （T142・パワー13000、タップ状態）を
    攻撃してバトルに勝つ。"""
    e = _build(rules,
               {"bz": ["T1351"], "deck": ["T001"] * 10},
               {"bz": ["T142"], "deck": ["T001"] * 15})
    for c in e.zlist("bz", 1):
        e.s.cards[c].tapped = True
    attacked = {}
    for _ in range(1200):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        hit = [k for k in keys
               if k.startswith("attack:T1351:") and "T142" in k]
        if kind == "attack" and hit and not attacked:
            e.answer([keys.index(hit[0])])
            attacked["yes"] = True
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
        if attacked and any(e.s.cards[c].defn == "T142"
                            for c in e.zlist("graveyard", 1)):
            break
    assert attacked.get("yes")
    assert any(e.s.cards[c].defn == "T142"
               for c in e.zlist("graveyard", 1))
    assert any(e.s.cards[c].defn == "T1351"
               for c in e.zlist("bz", 0))


def test_pilot496_taiman_denies_enter_during_attack(rules):
    """タイマン型: アタック中、相手は手札から
    クリーチャーを出せない（ブロック決定の
    時点で enter_bz が deny される）。"""
    e = _build(rules,
               {"bz": ["T1351"], "deck": ["T001"] * 10},
               {"bz": ["T004"], "hand": ["T001"],
                "deck": ["T001"] * 15})
    seen = {}

    def check(e):
        cid = _hand_cid(e, 1, "T001")
        seen["permits"] = e.permits(cid, "enter_bz")

    _attack_until_block(e, "T1351", check)
    assert seen["permits"] is False


def test_pilot496_meteo_cip_draws_three(rules):
    """メテヲ型: 出た時、カードを3枚引く。"""
    e = _build(rules,
               {"hand": ["T1352"], "mana": ["T005"] * 4
                + ["T047"] * 3, "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    before = len(e.zlist("hand", 0))
    _drive(e, play="T1352",
           stop=lambda e: len(e.zlist("hand", 0)) >= before + 2)
    # 支払いで手札が1枚減り、ドローで3枚増える
    assert len(e.zlist("hand", 0)) == before - 1 + 3


def test_pilot496_meteo_denies_by_hand_count(rules):
    """メテヲ型: 攻撃中、相手は自分の手札の
    枚数以下のコストのクリーチャーを出せない。
    手札2枚の時はコスト2（T001）は deny、
    コスト7（T142）は deny されない。"""
    e = _build(rules,
               {"bz": ["T1352"], "hand": ["T001", "T001"],
                "deck": ["T001"] * 10},
               {"bz": ["T004"], "hand": ["T001", "T142"],
                "deck": ["T001"] * 15})
    seen = {}

    def check(e):
        seen["low"] = e.permits(_hand_cid(e, 1, "T001"),
                                "enter_bz")
        seen["high"] = e.permits(_hand_cid(e, 1, "T142"),
                                 "enter_bz")

    # ブロックされないため、攻撃宣言の直後の決定
    # （攻撃が継続している間）で確認する
    done = {}
    for _ in range(1200):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "attack" and not done.get("attacked") \
                and "attack:T1352:player" in keys:
            e.answer([keys.index("attack:T1352:player")])
            done["attacked"] = True
            continue
        if done.get("attacked") and not done.get("checked"):
            check(e)
            done["checked"] = True
        if "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
        if done.get("checked"):
            break
    assert done.get("attacked")
    assert done.get("checked")
    assert seen["low"] is False
    assert seen["high"] is True
