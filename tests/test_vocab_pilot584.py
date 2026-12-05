"""語彙パイロット第584弾: own_creature_highest_power_condition
（各ターンの終わりに、すべてのクリーチャーの中で自分の
クリーチャーのパワーが一番大きければ、自分のマナゾーンの
カードを１枚、裏向きにしてもよい、pure 1件）。

新語彙なし。部品はすべて確立済み:
- 「すべてのクリーチャーの中で自分のクリーチャーの
  パワーが一番大きければ」は第582弾の確立形: (1)
  max_power {zone: bz, owner: you} > max_power {zone: bz,
  owner: opp}、(2) count {zone: bz, owner: any, filter:
  {power_ge: {max_power: 自分の最大}}} == 1（同点排除）。
- 「各ターンの終わりに」は when {event: turn_end}
  （player を付けない形。第574弾 dm23ex3-040 の登録形）。
- 「マナゾーンのカードを１枚、裏向きにしてもよい」は
  may [flip_down {select: {zone: mana, owner: you,
  count: 1}}]（第574弾の登録形と同形）。
残っていた dm23ex3-049 は max_power 式（第219弾）と
同点排除の数え（第582弾）が入る前に「全クリーチャー中の
パワー最大比較の条件は語彙が無い」とされたドリフト。
- T1504 ベルセルク型: dm23ex3-049 と同形。
踏み台: T001（マナ・盾役）/ T068（相手の中型 5000）/
T142（相手の巨獣 13000）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1504 = ("ガードマン（このクリーチャーをタップして、相手"
             "クリーチャーの攻撃先を、自分の他のクリーチャーから"
             "このクリーチャーに変更してもよい）\n"
             "W・ブレイカー（このクリーチャーはシールドを"
             "２つブレイクする）\n"
             "自分のマナゾーンに裏向きのカードが２枚以上"
             "なければ、このクリーチャーは攻撃できない。\n"
             "各ターンの終わりに、すべてのクリーチャーの中で"
             "自分のクリーチャーのパワーが一番大きければ、"
             "自分のマナゾーンのカードを１枚、裏向きにして"
             "もよい。（マナゾーンにある裏向きのカードは、"
             "マナの数字が１の無色カードとして扱う。その"
             "持ち主はそれをいつでも見てもよい）")

_MAX_YOU = {"max_power": {"zone": "bz", "owner": "you",
                          "filter": {"types": ["creature"]}}}

FORM_1504 = {
    "id": "T1504", "name": "T1504 ベルセルク型",
    "types": ["creature"], "civs": ["nature"], "cost": 3,
    "power": 8000, "races": ["オラクル・セレス", "ガイア・コマンド"],
    "mana": 1, "keywords": ["guardman", "double_breaker"],
    "text": TEXT_1504,
    "abilities": [
        {"kind": "static", "affects": "self",
         "if": {"not": {"cmp": [
             {"count": {"zone": "mana", "owner": "you",
                        "filter": {"face_down": True}}}, ">=", 2]}},
         "mod": {"deny": ["attack_creature", "attack_player"]}},
        {"kind": "trigger",
         "when": {"event": "turn_end"},
         "if": {"all": [
             {"cmp": [_MAX_YOU, ">",
                      {"max_power": {"zone": "bz", "owner": "opp",
                                     "filter": {"types": ["creature"]}}}]},
             {"cmp": [{"count": {"zone": "bz", "owner": "any",
                                 "filter": {"types": ["creature"],
                                            "power_ge": _MAX_YOU}}},
                      "==", 1]}]},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "flip_down",
                   "select": {"zone": "mana", "owner": "you",
                              "count": 1}}]}]}],
}


def test_pilot584_parse_and_skeleton():
    d = find(PROTO, "T1504")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1504
    parse_card(d, TABLES)


def _face_down_mana(e, p=0):
    return [c for c in e.zlist("mana", p)
            if e.s.cards[c].controller == p
            and e.s.cards[c].face_down]


def _drive(e, stop, may_yes=True):
    """stop(e, d) が真になる決定まで進める。may の諮問には
    may_yes で応え、諮問回数を返す。"""
    prompts = 0
    for _ in range(900):
        d = e.advance()
        if d is None:
            break
        if stop(d):
            return prompts
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no" and d["player"] == 0:
            prompts += 1
            want = "yes" if may_yes else "no"
            e.answer([keys.index(want)] if want in keys else [0])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("停止条件に到達しなかった")


def _setup(rules, own_bz, foe_bz):
    return setup(rules,
                 {"bz": own_bz, "mana": ["T001"] * 4,
                  "shield": ["T001"] * 5},
                 {"bz": foe_bz, "shield": ["T001"] * 5},
                 filler="T001", deck_size=10)


def _until_opp_charge():
    seen = {"first": True}

    def stop(d):
        if d["kind"] == "charge" and d["player"] == 1 \
                and not seen["first"]:
            return True
        seen["first"] = False
        return False
    return stop


def test_pilot584_flips_at_own_turn_end(rules):
    """自分の T1504（8000）が相手の最大（5000）より大きく
    単独最大なら、自分のターンの終わりに諮問され、
    yes でマナ１枚が裏向きになる。"""
    e = _setup(rules, ["T1504"], ["T068"])
    prompts = _drive(e, _until_opp_charge())
    assert prompts == 1
    assert len(_face_down_mana(e)) == 1


def test_pilot584_flips_at_opponent_turn_end_too(rules):
    """「各ターン」なので相手のターンの終わりにも諮問
    される（２回目の諮問に yes と答え、裏向き化の選択を
    済ませた直後で止めて照合する。なお自分の１ターン目は
    手札が空で pass のみの決定が提示されないため、最初の
    決定がそのままターン終わりの諮問になる）。"""
    e = _setup(rules, ["T1504"], ["T068"])
    prompts = 0
    second_flip_done = False
    for _ in range(900):
        d = e.advance()
        assert d is not None
        if prompts == 2 and second_flip_done:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no" and d["player"] == 0:
            prompts += 1
            e.answer([keys.index("yes")])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_cards":
            # 裏向き化の選択では、表向きのマナを選ぶ
            # （既に裏向きのカードも候補に出るため）
            pick = next(i for i, o in enumerate(d["options"])
                        if not e.s.cards[o["cid"]].face_down)
            e.answer([pick])
            if prompts == 2:
                second_flip_done = True
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
            if prompts == 2:
                second_flip_done = True
    assert prompts == 2
    assert len(_face_down_mana(e)) == 2


def test_pilot584_may_decline(rules):
    """対照: may を断れば裏向きにならない。"""
    e = _setup(rules, ["T1504"], ["T068"])
    prompts = _drive(e, _until_opp_charge(), may_yes=False)
    assert prompts == 1
    assert _face_down_mana(e) == []


def test_pilot584_no_prompt_on_tie(rules):
    """対照: T1504 が２体いると 8000 同点で「一番大きい」
    を満たさず、諮問自体が出ない。"""
    e = _setup(rules, ["T1504", "T1504"], ["T068"])
    prompts = _drive(e, _until_opp_charge())
    assert prompts == 0
    assert _face_down_mana(e) == []


def test_pilot584_no_prompt_when_opponent_is_larger(rules):
    """対照: 相手に 13000 がいれば諮問は出ない。"""
    e = _setup(rules, ["T1504"], ["T142"])
    prompts = _drive(e, _until_opp_charge())
    assert prompts == 0
    assert _face_down_mana(e) == []
