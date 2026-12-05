"""語彙パイロット第595弾: attack_end_trigger
（このクリーチャーの攻撃の終わりに、このクリーチャーを
手札に戻してもよい。そうしたら、このクリーチャーを
自分のアンタップしているタマシード１枚の上に置いても
よい、pure 1件）。

新語彙なし。部品はすべて確立済み:
- 「攻撃の終わりに」は trigger {when: {event:
  attack_end, subject: self}}（dmsd16-013 ボーン・
  スライムの登録形。あちらは「プレイヤーを攻撃した時」
  のため target: player が付くが、本カードは対象の
  限定が無いため付けない）。
- 「手札に戻してもよい」は may [move {ref: self,
  to: hand, reason: return, as: bounced}]（戻すは
  reason: return。第582弾のバウンスと同形）。
- 「そうしたら」は op: if {exists: {ref: bounced}} の
  ゲート（第592弾コアゲ形と同じ exists {ref} 分岐）。
- 「アンタップしているタマシードの上に置く」は
  may [choose {zone: bz, owner: you, filter:
  {types: [tamaseed], tapped: false}, count: 1}
  as base → move {ref: bounced, to: bz, reason: put,
  stack_evo: true, evo_source: {ref: base}}]
  （第563・564弾の stack_evo 確立形。下敷きの選択を
  choose で先に束縛する。動かす側は ref: self では
  なくバウンスで束縛した bounced を使う: 手札への
  移動で ref の世代が進み、self のままでは後段の
  move が引けなくなるため。第580弾の「破壊を跨ぐ
  ref は as で取り直す」と同じ世代の話）。
残っていた dmrp21-002 は数字の条項（CIP）が解けた形で
partial に残り、攻撃の終わりの自己退場＋重ね置きだけが
未構築だったドリフト。
- T1515 亜堕無型: dmrp21-002 と同形。
踏み台: T721（水タマシード役）/ T001（山札・盾役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1515 = ("スター進化：レクスターズまたは水のクリーチャー"
             "１体の上に置く。\nブロッカー\n"
             "このクリーチャーが召喚によって出た時、数字を１つ言う。"
             "次の自分のターンのはじめまで、相手はその数字と同じ"
             "コストを持つ呪文を唱えられず、同じコストを持つ相手の"
             "クリーチャーは攻撃もブロックもできない。\n"
             "このクリーチャーの攻撃の終わりに、このクリーチャーを"
             "手札に戻してもよい。そうしたら、このクリーチャーを"
             "自分のアンタップしているタマシード１枚の上に"
             "置いてもよい。")

_CIP = {"kind": "trigger",
        "when": {"event": "move", "to": "bz",
                 "reason": "summon", "subject": "self"},
        "effect": [
            {"op": "choose_number", "as": "n"},
            {"op": "modify",
             "select": {"zone": "hand", "owner": "opp",
                        "filter": {"types": ["spell"],
                                   "cost_le": {"declared": "n"},
                                   "cost_ge": {"declared": "n"}},
                        "count": "all"},
             "mod": {"deny": ["cast"]},
             "duration": "until_next_own_turn_start"},
            {"op": "modify",
             "select": {"zone": "bz", "owner": "opp",
                        "filter": {"types": ["creature"],
                                   "cost_le": {"declared": "n"},
                                   "cost_ge": {"declared": "n"}},
                        "count": "all"},
             "mod": {"deny": ["attack_player", "attack_creature",
                              "block"]},
             "duration": "until_next_own_turn_start"}]}

_ATTACK_END = {"kind": "trigger",
               "when": {"event": "attack_end", "subject": "self"},
               "effect": [
                   {"op": "may", "body": [
                       {"op": "move",
                        "select": {"ref": "self"},
                        "to": "hand", "reason": "return",
                        "as": "bounced"},
                       {"op": "if",
                        "cond": {"exists": {"ref": "bounced"}},
                        "then": [
                            {"op": "may", "body": [
                                {"op": "choose",
                                 "select": {"zone": "bz",
                                            "owner": "you",
                                            "filter": {
                                                "types": ["tamaseed"],
                                                "tapped": False},
                                            "count": 1},
                                 "as": "base"},
                                {"op": "move",
                                 "select": {"ref": "bounced"},
                                 "to": "bz", "reason": "put",
                                 "stack_evo": True,
                                 "evo_source": {"ref": "base"}}]}]}]}]}

FORM_1515 = {
    "id": "T1515", "name": "T1515 亜堕無型",
    "types": ["creature", "evolution"], "civs": ["water"],
    "cost": 4, "power": 5000,
    "races": ["アダムユニット", "デモニオ", "鬼レクスターズ"],
    "mana": 1, "star": True,
    "evolve_from": {"any_of": [{"race_has": "レクスターズ"},
                               {"civs": ["water"]}]},
    "keywords": ["blocker"],
    "text": TEXT_1515,
    "abilities": [_CIP, _ATTACK_END],
}


def test_pilot595_parse_and_skeleton():
    d = find(PROTO, "T1515")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1515
    parse_card(d, TABLES)


def _cid(e, defn, p=0):
    for c in e.zlist("bz", p) + e.zlist("hand", p):
        if e.s.cards[c].defn == defn \
                and e.s.cards[c].controller == p:
            return c
    return None


def _run(rules, bounce, place, with_seed=True):
    """T1515 で攻撃し、攻撃の終わりの may を bounce で、
    重ね置きの may を place で答える。相手の charge で
    止める。"""
    bz = ["T1515"] + (["T721"] if with_seed else [])
    e = setup(rules,
              {"bz": bz, "shield": ["T001"] * 5,
               "mana": ["T001"] * 3},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    yes_no_count = 0
    chose_base = False
    for _ in range(800):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            return e, yes_no_count, chose_base
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked \
                and "attack:T1515:player" in keys:
            e.answer([keys.index("attack:T1515:player")])
            attacked = True
        elif d["kind"] == "yes_no" and d["player"] == 0:
            yes_no_count += 1
            want = bounce if yes_no_count == 1 else place
            e.answer([keys.index("yes" if want else "no")])
        elif d["kind"] == "choose_cards" and d["player"] == 0:
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == "T721"]
            assert idx, keys
            e.answer(idx[:1])
            chose_base = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_pilot595_bounce_and_stack_on_tamaseed(rules):
    """攻撃の終わりに戻すことを選び、続けてアンタップ
    しているタマシード（T721）の上に置くと、T1515 は
    T721 を下敷きにしてバトルゾーンに戻る（下敷きの
    候補が１枚だけの時は選択の決定自体が出ず自動で
    決まる）。"""
    e, yn, chose = _run(rules, bounce=True, place=True)
    assert yn == 2
    top = _cid(e, "T1515")
    seed = _cid(e, "T721")
    assert top is not None and seed is not None
    assert e.s.cards[top].zone == "bz"
    assert e.s.cards[top].under == [seed]
    assert e.s.cards[seed].top_of == top


def test_pilot595_decline_bounce_stays(rules):
    """対照: 戻すことを断れば T1515 は場に残り、
    重ね置きの諮問は出ない。"""
    e, yn, chose = _run(rules, bounce=False, place=True)
    assert yn == 1 and not chose
    top = _cid(e, "T1515")
    assert e.s.cards[top].zone == "bz"
    assert e.s.cards[top].under == []


def test_pilot595_bounce_only_goes_to_hand(rules):
    """対照: 戻すが重ね置きを断れば T1515 は手札に
    残る。"""
    e, yn, chose = _run(rules, bounce=True, place=False)
    assert yn == 2 and not chose
    top = _cid(e, "T1515")
    assert e.s.cards[top].zone == "hand"


def test_pilot595_no_tamaseed_bounce_only(rules):
    """対照: タマシードが無ければ重ね置きは成立せず、
    戻した T1515 は手札に残る。"""
    e, yn, chose = _run(rules, bounce=True, place=True,
                        with_seed=False)
    assert not chose
    top = _cid(e, "T1515")
    assert e.s.cards[top].zone == "hand"
