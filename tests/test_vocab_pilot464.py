"""語彙パイロット第464弾: opponent_shield_placement_replacement
（pure 2件）— ドリフト（登録済み dmrp08-046 の
確立形）。

センサス（rejects 1,853件を取り直し）: pure
1,707件（960家族）/ multi 128件 / 空 gaps 18件。
範囲外の内訳: gr_summon 147 / aura 108（範囲外の
指定あり）/ hyperdimensional_zone 105 /
dragheart 45 / psychic_filter 45 /
hyperdimensional_summon 41 / out_of_game 23 /
duelist_link 20 / outside_game 12 / pandora_shift 4。
在範囲の pure 家族はすべて4件以下のロングテール。
第450〜463弾で個別評価して見送った候補群と残置群
（dm27-051 の発生源紐づけ、dmr09-v01 の複合、
broken_shields_no_s_trigger＝発生源紐づけ系）は
覆す根拠が無く再提案しない。本弾で新たに個別評価
して見送った候補: cost_reduce_per_element（pure 2
だが同一カードの2版で partial はスタブ＝全構築が
必要）、infinite_spell_cost_for_opponent
（cast_limit {count: 0} と等価か意味論が不確実）、
only_from_hand_play_restriction（プレイ選択肢側の
エンジン作業が要る）、per_civilization_selection
（文明の重複なし選択の意味論が未確立）、
first_turn_attack_trigger（2件は同一カードで、
片方の条項は攻撃ウィンドウの登場拒否という別機構）、
evolve_from_self_cost_reduce（コスト機構の確認が
必要）、power_set（∑龍2版で追加条項あり）。

選定: opponent_shield_placement_replacement
（pure 2件）。partial の注記「相手の行動に対する
置換効果を表す語彙が無い」は古い記録で、置換形は
登録済み dmrp08-046 バイクロ・チュリス（第78弾）
が確立済み — その条項は dm23rp4x-036 と完全に
同文面で、登録形は replace {when: {event: move,
to: shield, subject: {owner: opp}}, if:
{is_turn: opp}, instead: [move {select: {ref:
event.subject}, to: graveyard, reason: put}]}。
dmrp20-007 は置き先がマナゾーンに変わるだけの
同型変種＝第455〜457弾と同じ「注記が古い
ドリフト」の型。replace の subject が owner: opp
の先例は converted に28件ある（相手クリーチャーの
登場置換など）。
対象2件:
- dm23rp4x-036 ピッピ・修・ピヨッコ（火 /
  コスト2 / パワー3000 / 種族 アーマード・
  ファイアー・バード、mana 1、keywords なし、
  alias dm23rp4-036）。partial は骨格完備
  （text は公式全文、abilities 未構築、
  unsupported は本 gap のみ）。補完は
  abilities のみ（replace 1件）。
- dmrp20-007 ディダノス ＜デスフェニ.Star＞
  （闇・自然 / コスト5 / パワー11000 / 種族
  ジャイアント・ドラゴン, フェニックス,
  レクスターズ、mana 1、star: true、
  evolve_from {any_of: [レクスターズ,
  闇, 自然]}、keywords [double_breaker]、
  alias なし）。partial は離脱時の全捨て
  trigger が構築済みで、本 gap の replace が
  未解決なだけ。補完は abilities のみ
  （replace を trigger の前に挿入し2件）。

結論はドリフト（追加語彙・エンジン・defs・
スキーマ変更なし。新規の状態フィールドも無い）。
置換は任意ではない（文面に「てもよい」が無い）
ため optional は付けない — dmrp08-046 と同じ。
rust_stamp は第445弾起因で stale のまま据え置き
＝Python のみ動作。

identity 実測: dm23rp4x-036 は canon は自身、
aliases_for は [dm23rp4-036]（alias に rejects の
独自行は無い）。dmrp20-007 は canon は自身、
aliases_for は []。rule_convert.split:
dm23rp4x-036 は None（ブロッカーなし）、
dmrp20-007 は (['double_breaker'], 残文, [])
＝定型所有はキーワードのみで partial と一致。
対象・alias とも real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階で
照合済み。第456弾の教訓）。

proto: T1284（dm23rp4x-036 型）/ T1285
（dmrp20-007 型）。判別役は既存 proto を流用:
T548（手札シールド呪文＝配置の発生源）/ T655
（配置される側の識別役）/ T806（第284弾の
シールド化置換＝相手ターン外の配置）/ T006
（破壊呪文）/ T339（光マナ）/ T001（ダミー）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import (  # noqa: E402
    DefError, load_rules, load_tables, parse_card)
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

# ---------- 共通の形（登録済み dmrp08-046 と同形） ----------

def _replace(to):
    return {
        "kind": "replace",
        "when": {"event": "move", "to": "shield",
                 "subject": {"owner": "opp"}},
        "if": {"is_turn": "opp"},
        "instead": [{"op": "move",
                     "select": {"ref": "event.subject"},
                     "to": to, "reason": "put"}]}


REPLACE_GY = _replace("graveyard")
REPLACE_MANA = _replace("mana")

DISCARD_TRIGGER = {
    "kind": "trigger",
    "when": {"event": "move", "from": "bz", "to": "graveyard",
             "subject": "self"},
    "effect": [{"op": "discard",
                "select": {"zone": "hand", "owner": "opp",
                           "count": "all"}}]}

# ---------- dm23rp4x-036 ピッピ・修・ピヨッコ ----------

NAME_A = "ピッピ・修・ピヨッコ"
TEXT_A = ("相手のターン中に、相手が自身のシールドゾーンに"
          "カードを置く時、かわりに墓地に置く。")
FORM_A = {"name": NAME_A, "types": ["creature"], "civs": ["fire"],
          "cost": 2, "power": 3000,
          "races": ["アーマード・ファイアー・バード"],
          "mana": 1, "text": TEXT_A,
          "abilities": [REPLACE_GY]}

# ---------- dmrp20-007 ディダノス ＜デスフェニ.Star＞ ----------

NAME_B = "ディダノス ＜デスフェニ.Star＞"
TEXT_B = ("スター進化：レクスターズ、闇のクリーチャー、または"
          "自然のクリーチャー１体の上に置く。（このクリーチャーが"
          "離れる時、かわりに一番上のカードが離れる）\n"
          "W・ブレイカー\n"
          "相手のターン中に、相手がカードを自身のシールドゾーンに"
          "置く時、かわりにマナゾーンに置く。\n"
          "このカードがバトルゾーンから墓地に置かれた時、相手は"
          "自身の手札をすべて捨てる。")
FORM_B = {"name": NAME_B, "types": ["creature", "evolution"],
          "civs": ["darkness", "nature"], "cost": 5,
          "power": 11000,
          "races": ["ジャイアント・ドラゴン", "フェニックス",
                    "レクスターズ"],
          "mana": 1, "star": True,
          "evolve_from": {"any_of": [{"race_has": "レクスターズ"},
                                     {"civs": ["darkness"]},
                                     {"civs": ["nature"]}]},
          "keywords": ["double_breaker"], "text": TEXT_B,
          "abilities": [REPLACE_MANA, DISCARD_TRIGGER]}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


# ---------- parse / validation ----------

def test_pilot464_proto_parse(rules):
    for tid, form in (("T1284", FORM_A), ("T1285", FORM_B)):
        a = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power", "races",
                  "mana", "text", "abilities"):
            assert a[k] == form[k], (tid, k)
        parse_card(copy.deepcopy(a), TABLES)
    a = proto_card("T1284")
    assert "keywords" not in a and "star" not in a
    b = proto_card("T1285")
    assert b["keywords"] == ["double_breaker"]
    assert b["star"] is True
    assert b["evolve_from"] == FORM_B["evolve_from"]


def test_pilot464_form_parse():
    d = parse_card(copy.deepcopy({"id": "dm23rp4x-036", **FORM_A}),
                   TABLES)
    assert REPLACE_GY in d.abilities
    assert d.keywords == []
    d = parse_card(copy.deepcopy({"id": "dmrp20-007", **FORM_B}),
                   TABLES)
    assert REPLACE_MANA in d.abilities
    # discard op は parse で move {to: graveyard, reason:
    # discard} に正規化され、double_breaker は static に展開される
    trigs = [a for a in d.abilities if a["kind"] == "trigger"]
    assert len(trigs) == 1
    assert trigs[0]["effect"] == [{
        "op": "move",
        "select": {"zone": "hand", "owner": "opp", "count": "all"},
        "to": "graveyard", "reason": "discard"}]
    assert d.keywords == ["double_breaker"]


def test_pilot464_def_errors():
    cases = []

    def bad(mutate):
        form = {"id": "dmx-x", **copy.deepcopy(FORM_A)}
        mutate(form)
        cases.append(form)

    # if の is_turn は you/opp だけ
    bad(lambda f: f["abilities"][0]["if"].update(
        {"is_turn": "nobody"}))
    # when の event は既知のイベントだけ
    bad(lambda f: f["abilities"][0]["when"].update(
        {"event": "explode"}))
    # when の to は既知のゾーンだけ
    bad(lambda f: f["abilities"][0]["when"].update(
        {"to": "sideboard"}))
    # instead の op は既知の op だけ
    bad(lambda f: f["abilities"][0]["instead"][0].update(
        {"op": "explode"}))
    # instead の move の行き先は既知のゾーンだけ
    bad(lambda f: f["abilities"][0]["instead"][0].update(
        {"to": "sideboard"}))
    for form in cases:
        with pytest.raises(DefError):
            parse_card(form, TABLES)


# ---------- ドライバ ----------

def _drive(e, on_dec, limit=4000):
    for _ in range(limit):
        if e.s.result is not None:
            return "result"
        d = e.advance()
        if d is None:
            return "done"
        r = on_dec(e, d)
        if r == "stop":
            return "stopped"
        if r == "ok":
            continue
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards":
            e.answer(list(range(min(d.get("max", 1),
                                    len(d["options"])))))
        elif d["kind"] in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("driver limit reached")


# ---------- 配置シナリオ ----------

def _place_scenario(rules, source, caster):
    """source（T1284/T1285/None）が p0 の bz にある状態で、
    caster（"opp"=p1 / "you"=p0）が T548 を唱えて手札の
    T655 を自身のシールドに置こうとする。戻り値:
    (engine, T655 の cid, 配置側プレイヤー番号)。"""
    cp = 1 if caster == "opp" else 0
    spec = {"p0": {"deck": ["T001"] * 15},
            "p1": {"deck": ["T001"] * 15},
            "filler": "T001", "seed": 1, "deck_size": 20}
    if source:
        spec["p0"]["bz"] = [source]
    spec[f"p{cp}"]["hand"] = ["T548", "T655"]
    spec[f"p{cp}"]["mana"] = ["T339", "T339"]
    e = scenario.build(rules, spec)
    card = next(c for c in e.zlist("hand", cp)
                if e.s.cards[c].defn == "T655")
    st = {"played": False}

    def on_dec(e, d):
        keys = [o["key"] for o in d["options"]]
        if not st["played"] and d["kind"] == "main" \
                and d.get("player") == cp and "play:T548" in keys:
            st["played"] = True
            e.answer([keys.index("play:T548")])
            return "ok"
        if d["kind"] == "choose_cards" and st["played"]:
            hit = [i for i, o in enumerate(d["options"])
                   if o.get("cid") == card]
            if hit:
                e.answer([hit[0]])
                return "ok"
        if st["played"] and e.s.cards[card].zone in (
                "shield", "graveyard", "mana"):
            return "stop"
        return None

    _drive(e, on_dec)
    assert st["played"]
    return e, card, cp


def test_1284_opp_shield_place_goes_to_graveyard(rules):
    """本ケース（dm23rp4x-036 型）: 相手のターンに
    相手が手札のカードを自身のシールドに置く時、
    かわりに相手の墓地に置かれる。"""
    e, card, cp = _place_scenario(rules, "T1284", "opp")
    assert e.s.cards[card].zone == "graveyard"
    assert card in e.zlist("graveyard", 1)   # 持ち主の墓地
    assert card not in e.zlist("shield", 1)


def test_1285_opp_shield_place_goes_to_mana(rules):
    """本ケース（dmrp20-007 型）: 置き先がマナゾーンに
    変わる同型変種。かわりに相手のマナゾーンに置かれる。"""
    e, card, cp = _place_scenario(rules, "T1285", "opp")
    assert e.s.cards[card].zone == "mana"
    assert card in e.zlist("mana", 1)
    assert card not in e.zlist("shield", 1)


def test_no_source_shield_place_is_normal(rules):
    """判別: 発生源が無ければ通常どおりシールドに
    置かれる。"""
    e, card, cp = _place_scenario(rules, None, "opp")
    assert e.s.cards[card].zone == "shield"
    assert card in e.zlist("shield", 1)


def test_1284_own_shield_place_not_replaced(rules):
    """判別: subject {owner: opp} — 発生源の持ち主自身が
    自分のターンに自分のシールドに置く時は置換されない。"""
    e, card, cp = _place_scenario(rules, "T1284", "you")
    assert e.s.cards[card].zone == "shield"
    assert card in e.zlist("shield", 0)


# ---------- is_turn の判別: 相手ターン外の配置 ----------

def test_1284_no_replace_outside_opp_turn(rules):
    """判別: if {is_turn: opp} — 自分のターンに、相手の
    クリーチャーが破壊置換（T806）で相手のシールドに
    置かれる移動は置換されない（T806 の置換がそのまま
    通り、シールドに置かれる）。"""
    e = scenario.build(rules, {
        "p0": {"bz": ["T1284"], "hand": ["T006"],
               "mana": ["T655", "T655", "T655"],
               "deck": ["T001"] * 15},
        "p1": {"bz": ["T806", "T001"], "deck": ["T001"] * 15},
        "filler": "T001", "seed": 1, "deck_size": 20})
    victim = next(c for c in e.zlist("bz", 1)
                  if e.s.cards[c].defn == "T001")
    st = {"played": False, "rep": False}

    def on_dec(e, d):
        keys = [o["key"] for o in d["options"]]
        if not st["played"] and d["kind"] == "main" \
                and d.get("player") == 0 and "play:T006" in keys:
            st["played"] = True
            e.answer([keys.index("play:T006")])
            return "ok"
        if d["kind"] == "choose_cards" and st["played"]:
            hit = [i for i, o in enumerate(d["options"])
                   if o.get("cid") == victim]
            if hit:
                e.answer([hit[0]])
                return "ok"
        if d["kind"] == "choose_replacement" \
                and d.get("player") == 1:
            st["rep"] = True
            hit = [i for i, k in enumerate(keys) if "replace:" in k]
            assert hit, keys
            e.answer([hit[0]])
            return "ok"
        if st["rep"] and e.s.cards[victim].zone in (
                "shield", "graveyard"):
            return "stop"
        return None

    _drive(e, on_dec)
    assert st["played"] and st["rep"]     # T806 の置換が提示・受理された
    assert e.s.cards[victim].zone == "shield"
    assert victim in e.zlist("shield", 1)
    assert victim not in e.zlist("graveyard", 1)
