"""語彙パイロット第463弾: discard_replacement_entry
（pure 2件）— ドリフト（登録済み提督シリーズの
確立形）。

センサス（rejects 1,855件を取り直し）: pure
1,709件（961家族）/ multi 128件 / 空 gaps 18件。
範囲外の内訳: gr_summon 147 / aura 108（範囲外の
指定あり）/ hyperdimensional_zone 105 /
dragheart 45 / psychic_filter 45 /
hyperdimensional_summon 41 / out_of_game 23 /
duelist_link 20 / outside_game 12 / pandora_shift 4。
在範囲の pure 家族はすべて4件以下のロングテール。
第450〜462弾で個別評価して見送った候補群と残置群
（dm27-051 の発生源紐づけ、dmr09-v01 の複合、
broken_shields_no_s_trigger＝発生源紐づけ系）は
覆す根拠が無く再提案しない。本弾で新たに個別評価
して見送った候補: summon_from_mana（pure 2。
dmex15-a021 は split のパターン誤認というツール
側の問題で同型でなく、dmr19-010 はマナのカードを
盤上に重ねる新規 op が要る）、cast_from_mana /
entering_replacement / cast_opponent_spell /
choice_replacement / face_down_shield /
break_pre_event / hand_trigger_free_cast /
kirifudash_revo / name_restriction /
once_per_turn_free_summon_permission（いずれも
未確立の機構または同型でない組）。

選定: discard_replacement_entry（pure 2件）。
partial の注記「捨てられる時の置換を表す語彙が
無い」は古い記録で、置換形は登録済み提督シリーズ
dm21-006 聖霊提督セフィア・パルテノン /
dm21-015 炎竜提督ガウスブレイザーが確立済み
（CIP の choose {from_top: 3, look: true} →
種族フィルタで手札 → 残りを山札の下、と
zone: hand の replace {optional: true, when:
{event: move, to: graveyard, reason: discard,
subject: self}, if: {is_turn: opp}, instead:
[move self → bz, reason: summon]}）。
dm28-017 / dm28-018 はこの2件と同文面・同構造で、
差分は種族フィルタが単一種族な点と対象種族だけ
＝第455〜457弾と同じ「注記が古いドリフト」の型。
ただし残りを山札へ戻す move は dm21-006 の bare
形（position 無し）をそのまま写すと op_move の
既定 position: top で山札の上に戻ってしまう
（本弾で実測。公式文面は「一番下に戻す」）ため、
確立形 position: bottom / order: choose を明記
する（dmr15-s02 等の先例多数）。dm21-006 /
dm21-015 / dm24ex1-042 の bare 形が文面と食い違う
点は潜在的なデータ債務として記録のみ（本弾では
直さない）。
対象2件:
- dm28-017 氷牙提督マティアス卿（水 / コスト7 /
  パワー5000 / 種族 グランド・デビル, ナイト、
  mana 1、keywords なし、alias なし）。partial は
  断片 text のみのスタブ（abilities 未構築、
  unsupported は本 gap のみ）。補完は text
  （公式全文）＋abilities（trigger → replace の
  2件）。
- dm28-018 海王提督ラネーバ・早雲（水 / コスト7 /
  パワー5000 / 種族 ポセイディア・ドラゴン,
  サムライ、mana 1、keywords なし、alias なし）。
  partial は同型のスタブ。補完は同じく text＋
  abilities 2件（種族フィルタはサムライ）。

結論はドリフト（追加語彙・エンジン・defs・
スキーマ変更なし。新規の状態フィールドも無い）。
rust_stamp は第445弾起因で stale のまま据え置き
＝Python のみ動作。

identity 実測: 両対象とも canon は自身、
aliases_for は両方とも []（alias に rejects の
独自行は無い）。rule_convert.split は両行とも
None（定型所有なし＝登録ブロッカーなし）。
対象・alias とも real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階で
照合済み。第456弾の教訓）。

proto: T1282（dm28-017 型）/ T1283（dm28-018 型）。
判別役は既存 proto を流用: T799（ナイト＝手札
行き）/ T655（サムライ）/ T001（どちらの種族でも
ない）/ T117（相手の手札を捨てさせる呪文）/
T118（自分の手札を捨てる呪文）/ T030（水マナ）/
T008（闇マナ）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

# ---------- 共通の形（登録済み dm21-006 と同形） ----------

def _cip_trigger(race):
    return {
        "kind": "trigger",
        "when": {"event": "move", "to": "bz", "subject": "self"},
        "effect": [
            {"op": "choose",
             "select": {"zone": "deck", "owner": "you", "from_top": 3,
                        "look": True, "count": "all"},
             "as": "pile"},
            {"op": "move",
             "select": {"ref": "pile", "filter": {"races": [race]},
                        "count": "all"},
             "to": "hand", "reason": "return"},
            {"op": "move",
             "select": {"ref": "pile", "count": "all"},
             "to": "deck", "reason": "put",
             "position": "bottom", "order": "choose"}]}


REPLACE = {
    "kind": "replace", "zone": "hand", "optional": True,
    "when": {"event": "move", "to": "graveyard", "reason": "discard",
             "subject": "self"},
    "if": {"is_turn": "opp"},
    "instead": [{"op": "move", "select": {"ref": "self", "count": 1},
                 "to": "bz", "reason": "summon"}]}

# ---------- dm28-017 氷牙提督マティアス卿 ----------

NAME_A = "氷牙提督マティアス卿"
TEXT_A = ("このクリーチャーをバトルゾーンに出した時、自分の山札の"
          "上から３枚を表向きにする。その中からナイトをすべて手札に"
          "加え、残りを好きな順序で山札の一番下に戻す。\n"
          "相手のターン中に、このクリーチャーが自分の手札から捨て"
          "られる時、墓地に置くかわりにバトルゾーンに出してもよい。")
TRIGGER_A = _cip_trigger("ナイト")
FORM_A = {"name": NAME_A, "types": ["creature"], "civs": ["water"],
          "cost": 7, "power": 5000,
          "races": ["グランド・デビル", "ナイト"],
          "mana": 1, "text": TEXT_A,
          "abilities": [TRIGGER_A, REPLACE]}

# ---------- dm28-018 海王提督ラネーバ・早雲 ----------

NAME_B = "海王提督ラネーバ・早雲"
TEXT_B = ("このクリーチャーをバトルゾーンに出した時、自分の山札の"
          "上から３枚を表向きにする。その中からサムライをすべて手札に"
          "加え、残りを好きな順序で山札の一番下に戻す。\n"
          "相手のターン中に、このクリーチャーが自分の手札から捨て"
          "られる時、墓地に置くかわりにバトルゾーンに出してもよい。")
TRIGGER_B = _cip_trigger("サムライ")
FORM_B = {"name": NAME_B, "types": ["creature"], "civs": ["water"],
          "cost": 7, "power": 5000,
          "races": ["ポセイディア・ドラゴン", "サムライ"],
          "mana": 1, "text": TEXT_B,
          "abilities": [TRIGGER_B, REPLACE]}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


# ---------- parse / validation ----------

def test_pilot463_proto_parse(rules):
    for tid, form in (("T1282", FORM_A), ("T1283", FORM_B)):
        a = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power", "races",
                  "mana", "text", "abilities"):
            assert a[k] == form[k], (tid, k)
        assert "keywords" not in a
        parse_card(copy.deepcopy(a), TABLES)


def test_pilot463_form_parse():
    for cid, form, trig in (("dm28-017", FORM_A, TRIGGER_A),
                            ("dm28-018", FORM_B, TRIGGER_B)):
        d = parse_card(copy.deepcopy({"id": cid, **form}), TABLES)
        assert trig in d.abilities
        assert REPLACE in d.abilities
        assert d.keywords == []


def test_pilot463_def_errors():
    cases = []

    def bad(mutate):
        form = {"id": "dmx-x", **copy.deepcopy(FORM_A)}
        mutate(form)
        cases.append(form)

    # if の is_turn は you/opp だけ
    bad(lambda f: f["abilities"][1]["if"].update(
        {"is_turn": "nobody"}))
    # when の event は既知のイベントだけ
    bad(lambda f: f["abilities"][1]["when"].update(
        {"event": "explode"}))
    # instead の move の行き先は既知のゾーンだけ
    bad(lambda f: f["abilities"][1]["instead"][0].update(
        {"to": "sideboard"}))
    # choose の select の zone は既知のゾーンだけ
    bad(lambda f: f["abilities"][0]["effect"][0]["select"].update(
        {"zone": "sideboard"}))
    # filter の未知キー
    bad(lambda f: f["abilities"][0]["effect"][1]["select"][
        "filter"].update({"racesx": ["ナイト"]}))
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


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _tops(e, p):
    return [e.cdef(c).id for c in e.bz_tops(p)]


def _fix_deck_top(e, p, defns):
    """山札の上から defns の順に並べ替える（上＝先頭。
    第147弾の作法）。"""
    z = e.s.zones["deck"][p]
    tops = []
    for defn in defns:
        cid = next(c for c in z if e.s.cards[c].defn == defn)
        z.remove(cid)
        tops.append(cid)
    e.s.zones["deck"][p] = tops + z


# ---------- CIP: 上3枚から対象種族だけ手札へ ----------

def _summon_and_settle(rules, proto, pile_top):
    e = scenario.build(rules, {
        "p0": {"hand": [proto], "mana": ["T030"] * 7,
               "deck": ["T799", "T655", "T001"]},
        "p1": {"deck": ["T001"] * 15},
        "filler": "T001", "seed": 1, "deck_size": 20})
    # 先頭はターン開始時のドロー（T001）で、その下に pile_top を置く
    _fix_deck_top(e, 0, ["T001"] + pile_top)
    st = {"played": False}

    def on_dec(e, d):
        keys = [o["key"] for o in d["options"]]
        if not st["played"] and d["kind"] == "main" \
                and d.get("player") == 0 and f"play:{proto}" in keys:
            st["played"] = True
            e.answer([keys.index(f"play:{proto}")])
            return "ok"
        if st["played"] and d["kind"] == "charge" \
                and d.get("player") == 1:
            return "stop"
        return None

    _drive(e, on_dec)
    assert st["played"]
    return e


def test_1282_cip_takes_knight_only(rules):
    """本ケース（dm28-017 型）: 上3枚 [ナイト, サムライ,
    テスト] からナイトだけが手札に加わり、残り2枚は
    山札の一番下へ戻る。"""
    e = _summon_and_settle(rules, "T1282", ["T799", "T655", "T001"])
    assert _tops(e, 0) == ["T1282"]
    hand = [d for d in _defns(e, "hand", 0) if d != "T001"]
    assert hand == ["T799"]                    # ナイトだけ手札へ
    deck = _defns(e, "deck", 0)
    assert "T799" not in deck
    assert sorted(deck[-2:]) == ["T001", "T655"]   # 残りは一番下
    assert deck.count("T655") == 1 and deck.count("T001") >= 1


def test_1283_cip_takes_samurai_only(rules):
    """本ケース（dm28-018 型）: 同じ上3枚からサムライ
    だけが手札に加わり、ナイトは山札の一番下へ。"""
    e = _summon_and_settle(rules, "T1283", ["T799", "T655", "T001"])
    assert _tops(e, 0) == ["T1283"]
    hand = [d for d in _defns(e, "hand", 0) if d != "T001"]
    assert hand == ["T655"]                    # サムライだけ手札へ
    deck = _defns(e, "deck", 0)
    assert "T655" not in deck
    assert sorted(deck[-2:]) == ["T001", "T799"]   # 残りは一番下


def test_1282_cip_no_match_all_to_bottom(rules):
    """判別: 対象種族が1枚もなければ全て山札の
    一番下へ戻り、手札には何も加わらない。"""
    e = _summon_and_settle(rules, "T1282", ["T655", "T001", "T001"])
    hand = [d for d in _defns(e, "hand", 0) if d != "T001"]
    assert hand == []
    deck = _defns(e, "deck", 0)
    assert sorted(deck[-3:]) == ["T001", "T001", "T655"]


# ---------- 置換: 相手のターンに捨てられる時 ----------

def _discard_scenario(rules, caster, victim_proto, accept):
    """caster が手札を捨てさせる側、victim_proto が
    捨てられる側。accept は choose_replacement への
    応答（True=置換する / False=辞退 / None=提示自体
    が無いことを期待）。戻り値: (engine, victim cid,
    置換提示を見たか)。"""
    if caster == "opp":
        spec = {"p0": {"hand": [victim_proto, "T001"]},
                "p1": {"hand": ["T117"], "mana": ["T008"] * 4,
                       "deck": ["T001"] * 15}}
        play_key, player = "play:T117", 1
    else:
        spec = {"p0": {"hand": ["T118", victim_proto],
                       "mana": ["T008"] * 2},
                "p1": {"deck": ["T001"] * 15}}
        play_key, player = "play:T118", 0
    e = scenario.build(rules, {**spec,
                               "filler": "T001", "seed": 1,
                               "deck_size": 20})
    victim = next(c for c in e.zlist("hand", 0)
                  if e.s.cards[c].defn == victim_proto)
    st = {"played": False, "rep_seen": False, "settled": False}

    def on_dec(e, d):
        keys = [o["key"] for o in d["options"]]
        if not st["played"] and d["kind"] == "main" \
                and d.get("player") == player and play_key in keys:
            st["played"] = True
            e.answer([keys.index(play_key)])
            return "ok"
        if d["kind"] == "choose_cards" and st["played"] \
                and not st["settled"]:
            hit = [i for i, o in enumerate(d["options"])
                   if o.get("cid") == victim]
            if hit:
                e.answer([hit[0]])
                return "ok"
        if d["kind"] == "choose_replacement" \
                and d.get("player") == 0:
            st["rep_seen"] = True
            if accept:
                hit = [i for i, k in enumerate(keys)
                       if "replace:" in k]
                assert hit, keys
                e.answer([hit[0]])
            else:
                assert "decline" in keys, keys
                e.answer([keys.index("decline")])
            return "ok"
        if st["played"] and e.s.cards[victim].zone in ("bz",
                                                       "graveyard"):
            st["settled"] = True
            return "stop"
        return None

    _drive(e, on_dec)
    assert st["played"]
    return e, victim, st["rep_seen"]


def test_1282_replace_enters_instead_of_graveyard(rules):
    """本ケース: 相手のターンに相手の呪文で手札から
    捨てられる時、置換を選べば墓地ではなく
    バトルゾーンに出る。"""
    e, victim, seen = _discard_scenario(rules, "opp", "T1282", True)
    assert seen
    assert e.s.cards[victim].zone == "bz"
    assert victim not in e.zlist("graveyard", 0)


def test_1283_replace_enters_instead_of_graveyard(rules):
    """本ケース（dm28-018 型）: 同じ置換が働く。"""
    e, victim, seen = _discard_scenario(rules, "opp", "T1283", True)
    assert seen
    assert e.s.cards[victim].zone == "bz"
    assert victim not in e.zlist("graveyard", 0)


def test_1282_replace_decline_goes_to_graveyard(rules):
    """判別: 置換は任意（optional）。辞退すれば
    通常どおり墓地に置かれる。"""
    e, victim, seen = _discard_scenario(rules, "opp", "T1282", False)
    assert seen
    assert e.s.cards[victim].zone == "graveyard"
    assert victim not in e.zlist("bz", 0)


def test_1282_no_replace_on_own_turn(rules):
    """判別: 自分のターンに自分の呪文で捨てる時は
    if {is_turn: opp} が満たされず、置換の提示自体が
    無く墓地に置かれる。"""
    e, victim, seen = _discard_scenario(rules, "you", "T1282", None)
    assert not seen
    assert e.s.cards[victim].zone == "graveyard"
    assert victim not in e.zlist("bz", 0)
