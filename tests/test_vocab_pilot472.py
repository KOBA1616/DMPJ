"""語彙パイロット第472弾: rinfinity（輪廻∞、pure 2件）
— ドリフト（第267弾の確立形 rinne）。

センサス（rejects 1,839件）: pure 1,693件 / multi
128件 / 空 gaps 18件。範囲外は第471弾の記録と同じ。
在範囲の pure 家族はすべて4件以下。第450〜471弾で
個別評価して見送った候補群は再提案しない。本弾で
個別に評価して見送った候補: knight_magic（pure 2。
2件ともツインパクトの面が partial に無く、呪文側の
再使用機構も未確立で同型でない）/ multi_zone_selection
（pure 2。攻撃時に対手が3枚選んで墓地の形と、出た時に
墓地またはマナから3枚まで戻す形で不均一）/
trigger_nullification（pure 2。誘発抑止の発生源条件が
2件で異なり、他条項も重い）/ attack_payment（pure 2。
攻撃時の支払い機構が無く、片方はツインパクト）。

選定: rinfinity の pure 2件は同名カード
《天地命動 バラギアラ》のツインパクト2印刷で、
クリーチャー面は登録済み dm26rp3-s011（同名の
別印刷・輪廻虹災）の登録形と完全同一（rinne:
true＋召喚時マナ全アンタップ＋cast {via: rinne}
の repeat チャージ、第267弾で確立）。残る呪文面も
既存語彙のみで書けるため、全面構築で2件とも対象に
できる。partial の注記「輪廻∞を表す語彙が無い」は
第267弾の実装を見落とした古い記録＝ドリフト。

対象:
- dm22rp2x-sp2 天地命動 バラギアラ / 輪廻暴聖
  （呪文面: 光 / コスト5 / S・トリガー。相手は自身の
  アンタップしているクリーチャーを2体選んでタップ
  ＋1ドロー）。canon は自身、aliases は
  [dm22rp2-sp2, dmrp08-mh01]。
- dm23ex2-003 天地命動 バラギアラ / 輪廻暴氷
  （呪文面: 水 / コスト4。山札の上3枚を見て2枚を
  手札に加え、残りを山札の下）。canon は自身、
  aliases は [dmrp08-mh02]。
対象 id は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階で
実測。登録済み dm26rp3-s011 は別 id の正本）。

形: ツインパクト全面構築（partial はクリーチャー
面の平坦化骨格のみで faces が無い）。
クリーチャー面は dm26rp3-s011 の登録形と同一。
呪文面: 暴聖 = keywords [s_trigger] + spell
[tap {select: {zone: bz, owner: opp, chooser: opp,
filter: {types: [creature], tapped: false},
count: 2}}, draw {count: 1}]。暴氷 = spell
[choose {from_top: 3, look, count: all} as pile →
choose {ref: pile, count: 2} as keep → move
{ref: keep} to hand → move {ref: pile, count: all}
to deck bottom]（T119 型の確立イディオム）。

proto: T1296（dm22rp2x-sp2 型）/ T1297
（dm23ex2-003 型）。判別役: T030（光マナ役）/
T003（水マナ役）/ T001（自然素体・相手役）/
T008（闇クリーチャー役）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので scenario.build を直接使う
（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402
from tests.test_vocab_pilot470 import _defns  # noqa: E402

TABLES = load_tables()

CREATURE_TEXT_A = (
    "このクリーチャーが召喚によって出た時、自分のマナゾーンにあるカードをすべてアンタップする。\n"
    "輪廻∞（ルビ：リンフィニティ）：このカードの呪文側を、バトルゾーンに置いたまま唱えてもよい（コストは支払う）。そうした時、自分の《天地命動 バラギアラ》１体につき、自分の山札の上から１枚をマナゾーンに置く。\n"
    "T・ブレイカー")
CREATURE_TEXT_B = CREATURE_TEXT_A.replace(
    "輪廻∞（ルビ：リンフィニティ）：", "輪廻∞：")
CHARGE_TRIGGER = {
    "kind": "trigger",
    "when": {"event": "cast", "via": "rinne", "subject": "self"},
    "effect": [{"op": "repeat",
                "times": {"count": {"zone": "bz", "owner": "you",
                                    "filter": {"name_has": "天地命動 バラギアラ"}}},
                "body": [{"op": "move",
                          "select": {"zone": "deck", "owner": "you",
                                     "from_top": 1},
                          "to": "mana", "reason": "put"}]}]}
UNTAP_TRIGGER = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self",
             "reason": "summon"},
    "effect": [{"op": "untap",
                "select": {"zone": "mana", "owner": "you",
                           "count": "all"}}]}


def _creature_face(text):
    return {"name": "天地命動 バラギアラ", "types": ["creature"],
            "civs": ["nature"], "cost": 9, "power": 17000,
            "races": ["マスター・ハザード", "グランセクト"],
            "keywords": ["triple_breaker"], "rinne": True,
            "abilities": [UNTAP_TRIGGER, CHARGE_TRIGGER],
            "text": text}


FORM_A = {"id": "dm22rp2x-sp2",
          "name": "天地命動 バラギアラ / 輪廻暴聖",
          "faces": [
              _creature_face(CREATURE_TEXT_A),
              {"name": "輪廻暴聖", "types": ["spell"],
               "civs": ["light"], "cost": 5,
               "keywords": ["s_trigger"],
               "spell": [
                   {"op": "tap",
                    "select": {"zone": "bz", "owner": "opp",
                               "chooser": "opp",
                               "filter": {"types": ["creature"],
                                          "tapped": False},
                               "count": 2}},
                   {"op": "draw", "count": 1}],
               "text": ("S・トリガー\n"
                        "相手は、自身のアンタップしているクリーチャーを２体選んでタップする。\n"
                        "カードを１枚引く。")}]}
FORM_B = {"id": "dm23ex2-003",
          "name": "天地命動 バラギアラ / 輪廻暴氷",
          "faces": [
              _creature_face(CREATURE_TEXT_B),
              {"name": "輪廻暴氷", "types": ["spell"],
               "civs": ["water"], "cost": 4,
               "spell": [
                   {"op": "choose",
                    "select": {"zone": "deck", "owner": "you",
                               "from_top": 3, "look": True,
                               "count": "all"},
                    "as": "pile"},
                   {"op": "choose",
                    "select": {"ref": "pile", "count": 2},
                    "as": "keep"},
                   {"op": "move", "select": {"ref": "keep"},
                    "to": "hand", "reason": "return"},
                   {"op": "move",
                    "select": {"ref": "pile", "count": "all"},
                    "to": "deck", "position": "bottom",
                    "reason": "put"}],
               "text": ("自分の山札の上から３枚を見る。その中から２枚を自分の手札に加え、残りの１枚を山札の下に置く。")}]}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _drive2(e, play_key=None, stop=None, limit=800):
    """choose_cards は min 件すべて選ぶ版ドライバ。"""
    played = []
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if stop is not None and stop(e):
            return played
        if kind == "main" and play_key and play_key in keys \
                and not played:
            played.append(play_key)
            e.answer([keys.index(play_key)])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            e.answer(list(range(d.get("min", 0))))
        elif kind == "block":
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no" in keys:
            e.answer([keys.index("no")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop is not None and stop(e):
            return played
    return played


# ---------- parse / validation ----------

def test_pilot472_proto_parse(rules):
    for tno, form in (("T1296", FORM_A), ("T1297", FORM_B)):
        c = proto_card(tno)
        assert c["name"] == form["name"]
        assert c["faces"] == form["faces"]
        d = rules.cards[tno]
        assert d.faces[0].rinne is True
        assert d.faces[1].spell == form["faces"][1]["spell"]


def test_pilot472_form_raw_parse():
    for form in (FORM_A, FORM_B):
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.faces[0].rinne is True
        # triple_breaker は parse で static 1件に展開される
        assert [a["kind"] for a in d.faces[0].abilities] == \
            ["static", "trigger", "trigger"]
        assert d.faces[0].abilities[1:] == \
            form["faces"][0]["abilities"]
        assert d.faces[1].spell == form["faces"][1]["spell"]


# ---------- 実挙動 ----------

def test_summon_untaps_all_mana(rules):
    """召喚によって出ると、支払いでタップしたマナを
    含め自分のマナがすべてアンタップする。"""
    e = _build(rules,
               {"hand": ["T1296"],
                "mana": ["T001"] * 9,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    played = _drive2(
        e, play_key="play:T1296:0",
        stop=lambda e: "T1296" in _defns(e, "bz")
        and not any(e.s.cards[c].tapped
                    for c in e.zlist("mana", 0)))
    assert played == ["play:T1296:0"]
    mana = e.zlist("mana", 0)
    assert len(mana) == 9
    assert not any(e.s.cards[c].tapped for c in mana)


def test_rinne_cast_bousei(rules):
    """輪廻暴聖を rinne で唱える: 相手のクリーチャー
    2体がタップし、1枚引き、バラギアラ1体につき
    1枚マナチャージ。カードは場に残る。"""
    e = _build(rules,
               {"bz": ["T1296"],
                "mana": ["T030", "T001", "T001", "T001", "T001"],
                "deck": ["T001"] * 15},
               {"bz": ["T001", "T008"], "deck": ["T001"] * 15})
    hand0 = len(_defns(e, "hand"))
    mana0 = len(_defns(e, "mana"))
    played = _drive2(
        e, play_key="play:T1296:1:rinne",
        stop=lambda e: len(_defns(e, "hand")) == hand0 + 1
        and len(_defns(e, "mana")) == mana0 + 1)
    assert played == ["play:T1296:1:rinne"]
    assert len(_defns(e, "hand")) == hand0 + 1
    assert len(_defns(e, "mana")) == mana0 + 1  # チャージ1枚
    assert "T1296" in _defns(e, "bz")           # 場に残る
    assert "T1296" not in _defns(e, "graveyard")
    opp_bz = [c for c in e.bz_tops(1)]
    assert len(opp_bz) == 2
    assert all(e.s.cards[c].tapped for c in opp_bz)


def test_rinne_cast_boushyou_and_hand_cast_no_charge(rules):
    """輪廻暴氷を rinne で唱える: 上3枚から2枚が
    手札、残り1枚が山札の下、チャージ1枚。
    判別: 手札から呪文面を普通に唱えた時は
    チャージしない。"""
    e = _build(rules,
               {"bz": ["T1297"],
                "mana": ["T003", "T001", "T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    hand0 = len(_defns(e, "hand"))
    mana0 = len(_defns(e, "mana"))
    played = _drive2(
        e, play_key="play:T1297:1:rinne",
        stop=lambda e: len(_defns(e, "hand")) == hand0 + 2
        and len(_defns(e, "mana")) == mana0 + 1)
    assert played == ["play:T1297:1:rinne"]
    assert len(_defns(e, "hand")) == hand0 + 2
    assert len(_defns(e, "mana")) == mana0 + 1
    assert "T1297" in _defns(e, "bz")
    # 手札からの通常詠唱ではチャージしない
    e2 = _build(rules,
                {"hand": ["T1297"],
                 "mana": ["T003", "T001", "T001", "T001"],
                 "deck": ["T001"] * 15},
                {"deck": ["T001"] * 15})
    mana0 = len(_defns(e2, "mana"))
    hand0 = len(_defns(e2, "hand"))
    played = _drive2(
        e2, play_key="play:T1297:1",
        stop=lambda e: len(_defns(e, "hand")) == hand0 + 1
        and "T1297" in _defns(e, "graveyard"))
    assert played == ["play:T1297:1"]
    assert len(_defns(e2, "mana")) == mana0  # チャージなし
