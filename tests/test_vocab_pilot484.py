"""語彙パイロット第484弾: attack_chance
（ツインパクト呪文面のアタック・チャンス、
pure 3件全件）— ドリフト（呪文面の declare
＋play_free {face: spell} の確立形）。

gap 名 attack_chance と partial の注記
「アタック・チャンスを表す語彙が無い」は
古い記録で、部品はすべて確立済みだった:
- アタック・チャンス自体は単体呪文で
  declare {zone: hand, when: {event: attack,
  subject: {owner: you, filter: ...}}} →
  may [play_free {select: {ref: self}}]
  の確立形（第24弾・proto T066、登録済み
  dmr06-042 ほか多数）。
- ツインパクトでは宣言の走査が面ごとに
  行われ（combat._declarable は faces を
  列挙する）、呪文面に置いた declare が
  手札にある時に提示される。唱える面は
  play_free の face: spell（ラスト・
  バーストの「呪文側」指定の先例）で
  明示する。場にある時は zone: hand の
  declare は提示されず、呪文面は従来どおり
  スマッシュ・バースト（cast_face）で
  唱える。第455弾の見送り理由（「自分の
  呪文面を場に置いたまま唱える別機構」）は
  スマッシュ・バースト側の機構で、
  アタック・チャンスは手札からの宣言
  である点を取り違えたものだった。

対象は pure 3件全件:
- dmex17-110 緊急機装エクス・コプター /
  合身秘伝メカ・マシーン（proto T1325 型、
  alias 無し。partial 骨格完備で呪文面に
  declare を補完）
- dmex17-131 味息子サン・グリル /
  千切秘伝ワイルド・ベジタブル
  （proto T1326 型、alias 無し。同上）
- dmex17-124 熱血姫様プリン /
  狩人秘伝ハンター・ファイア
  （proto T1327 型、alias 無し。partial は
  仮置き faces のみのため全面構築。
  呪文面のバトルは登録済み単体版
  dmr07-032 の force_battle 形）
対象 id は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml /
proto.yaml / converted.yaml のいずれにも
未登録（選定段階で実測）。identity 実測で
canon は各対象自身・aliases 無し。

センサス（rejects 1,807件）: pure 1,661件
（941家族）/ multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の
作法）。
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

_DECLARE_MACH = {
    "kind": "declare", "zone": "hand",
    "when": {"event": "attack",
             "subject": {"owner": "you",
                         "filter": {"race_has": "グレートメカオー"}}},
    "effect": [{"op": "may", "body": [
        {"op": "play_free", "select": {"ref": "self"},
         "face": "spell"}]}]}

FORM_COPTER = {
    "id": "dmex17-110",
    "faces": [
        {"name": "緊急機装エクス・コプター",
         "types": ["creature"], "civs": ["water"],
         "cost": 4, "power": 3000,
         "races": ["グレートメカオー"],
         "abilities": [
             {"kind": "trigger",
              "when": {"event": "move", "to": "bz",
                       "subject": "self"},
              "effect": [
                  {"op": "modify", "select": {"ref": "self"},
                   "mod": {"deny": ["be_chosen", "be_attacked"]},
                   "duration": "until_next_own_turn_start"}]},
             {"kind": "trigger",
              "when": {"event": "attack", "subject": "self"},
              "effect": [{"op": "may", "body": [
                  {"op": "cast_face", "face": 1}]}]}]},
        {"name": "合身秘伝メカ・マシーン",
         "types": ["spell"], "civs": ["water"], "cost": 4,
         "abilities": [copy.deepcopy(_DECLARE_MACH)],
         "spell": [{"op": "draw", "count": 2}]}],
    "mana": 1,
    "text": ("緊急機装エクス・コプター: ジャストダイバー"
             "（このクリーチャーが出た時、次の自分のターン"
             "のはじめまで、このクリーチャーは相手に選ばれず、"
             "攻撃されない） / スマッシュ・バースト（この"
             "クリーチャーが攻撃する時、このカードの呪文側を、"
             "バトルゾーンに置いたままコストを支払わずに"
             "唱えてもよい） ／ 合身秘伝メカ・マシーン: "
             "アタック・チャンス：グレートメカオー（自分の"
             "グレートメカオーが攻撃する時、この呪文をコストを"
             "支払わずに唱えてもよい） / カードを２枚引く。")}

_DECLARE_VEGE = {
    "kind": "declare", "zone": "hand",
    "when": {"event": "attack",
             "subject": {"owner": "you",
                         "filter": {"race_has": "ワイルド・ベジーズ"}}},
    "effect": [{"op": "may", "body": [
        {"op": "play_free", "select": {"ref": "self"},
         "face": "spell"}]}]}

FORM_GRILL = {
    "id": "dmex17-131",
    "faces": [
        {"name": "味息子サン・グリル",
         "types": ["creature"], "civs": ["nature"],
         "cost": 3, "power": 3000,
         "races": ["ワイルド・ベジーズ"],
         "abilities": [
             {"kind": "trigger",
              "when": {"event": "attack", "subject": "self"},
              "effect": [{"op": "may", "body": [
                  {"op": "cast_face", "face": 1}]}]}]},
        {"name": "千切秘伝ワイルド・ベジタブル",
         "types": ["spell"], "civs": ["nature"], "cost": 3,
         "abilities": [copy.deepcopy(_DECLARE_VEGE)],
         "spell": [
             {"op": "choose",
              "select": {"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]},
                         "count": 1},
              "as": "target"},
             {"op": "modify", "select": {"ref": "target"},
              "mod": {"power": 6000, "breaks_add": 1},
              "duration": "end_of_turn"}]}],
    "mana": 1,
    "text": ("味息子サン・グリル: スマッシュ・バースト（この"
             "クリーチャーが攻撃する時、このカードの呪文側を、"
             "バトルゾーンに置いたままコストを支払わずに"
             "唱えてもよい） ／ 千切秘伝ワイルド・ベジタブル: "
             "アタック・チャンス：ワイルド・ベジーズ（自分の"
             "ワイルド・ベジーズが攻撃する時、この呪文をコストを"
             "支払わずに唱えてもよい） / このターン、自分の"
             "クリーチャー１体のパワーは+6000され、シールドを"
             "さらに１つブレイクする。")}

_DECLARE_HUNTER = {
    "kind": "declare", "zone": "hand",
    "when": {"event": "attack",
             "subject": {"owner": "you",
                         "filter": {"race_has": "ハンター"}}},
    "effect": [{"op": "may", "body": [
        {"op": "play_free", "select": {"ref": "self"},
         "face": "spell"}]}]}

FORM_PRIN = {
    "id": "dmex17-124",
    "faces": [
        {"name": "熱血姫様プリン",
         "types": ["creature"], "civs": ["fire"],
         "cost": 5, "power": 5000,
         "races": ["ハンター", "エイリアン"],
         "keywords": ["s_trigger"],
         "abilities": [
             {"kind": "trigger",
              "when": {"event": "attack", "subject": "self"},
              "effect": [{"op": "may", "body": [
                  {"op": "cast_face", "face": 1}]}]}]},
        {"name": "狩人秘伝ハンター・ファイア",
         "types": ["spell"], "civs": ["fire"], "cost": 4,
         "abilities": [copy.deepcopy(_DECLARE_HUNTER)],
         "spell": [
             {"op": "force_battle",
              "a": {"zone": "bz", "owner": "you",
                    "filter": {"types": ["creature"],
                               "race_has": "ハンター"},
                    "count": 1},
              "b": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]},
                    "count": 1}}]}],
    "mana": 1,
    "text": ("熱血姫様プリン: S・トリガー（このクリーチャーを"
             "シールドゾーンから手札に加える時、コストを"
             "支払わずにすぐ召喚してもよい） / スマッシュ・"
             "バースト（このクリーチャーが攻撃する時、この"
             "カードの呪文側を、バトルゾーンに置いたまま"
             "コストを支払わずに唱えてもよい） ／ "
             "狩人秘伝ハンター・ファイア: アタック・チャンス："
             "ハンター（自分のハンターが攻撃する時、この呪文を"
             "コストを支払わずに唱えてもよい） / 自分の"
             "ハンター・クリーチャー１体と、相手のクリーチャーを"
             "１体選び、その２体をバトルさせる。")}

FORMS = {"dmex17-110": FORM_COPTER,
         "dmex17-131": FORM_GRILL,
         "dmex17-124": FORM_PRIN}
PROTO_OF = {"dmex17-110": "T1325",
            "dmex17-131": "T1326",
            "dmex17-124": "T1327"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


# ---------- parse / validation ----------

def test_pilot484_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        assert c["mana"] == form["mana"]
        assert c["text"] == form["text"]
        for fi, ff in enumerate(form["faces"]):
            pf = c["faces"][fi]
            for k in ("name", "types", "civs", "cost", "power",
                      "races", "keywords", "abilities", "spell"):
                if k in ff:
                    assert pf[k] == ff[k], (PROTO_OF[tid], fi, k)
        d = rules.cards[PROTO_OF[tid]]
        for fi, ff in enumerate(form["faces"]):
            if "abilities" in ff:
                got = d.faces[fi].abilities
                # s_trigger 等のキーワード展開分は末尾一致で見る
                assert got[-len(ff["abilities"]):] == \
                    ff["abilities"], (PROTO_OF[tid], fi)
            if "spell" in ff:
                assert d.faces[fi].spell == ff["spell"]


def test_pilot484_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        for fi, ff in enumerate(form["faces"]):
            if "abilities" in ff:
                got = d.faces[fi].abilities
                assert got[-len(ff["abilities"]):] == \
                    ff["abilities"]
            if "spell" in ff:
                assert d.faces[fi].spell == ff["spell"]


def test_pilot484_invalid_forms():
    bad = copy.deepcopy(FORM_COPTER)
    bad["faces"][1]["abilities"][0]["when"]["event"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_PRIN)
    bad["faces"][1]["spell"][0]["a"]["filter"]["bogus_key"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _ready_attacker(e, defn, p=0):
    cid = next(c for c in e.zlist("bz", p)
               if e.s.cards[c].defn == defn)
    e.s.cards[cid].entered_turn = -1
    return cid


def _attack_drive(e, attacker_defn, target_defn, stop,
                  choose_defn=None, limit=900):
    """attacker_defn で攻撃し、declare 提示があれば
    target_defn の宣言を選ぶ。stop(e) で終了。"""
    seen = {"declare": False}
    for _ in range(limit):
        if stop(e):
            return seen
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind.startswith("declare"):
            hit = [i for i, o in enumerate(d["options"])
                   if o["key"].startswith(f"declare:{target_defn}")]
            if hit:
                seen["declare"] = True
                e.answer([hit[0]])
            else:
                e.answer([])
        elif kind == "attack":
            atk = [i for i, o in enumerate(d["options"])
                   if "cid" in o
                   and e.s.cards[o["cid"]].defn == attacker_defn]
            e.answer([atk[0]] if atk else [0])
        elif kind == "choose_cards" and choose_defn:
            idx = [i for i, o in enumerate(d["options"])
                   if e.s.cards[o["cid"]].defn == choose_defn]
            e.answer(idx[:max(d.get("min", 0), 1)] if idx
                     else list(range(d.get("min", 0))))
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        else:
            e.answer(list(range(d.get("min", 0))))
    return seen


def test_pilot484_copter_attack_chance(rules):
    """コプター型: 自分のグレートメカオー（T1109）の
    攻撃時に、手札の T1325 の呪文面を宣言して
    無料で唱え、2枚引いて墓地へ行く。"""
    e = _build(rules,
               {"bz": ["T1109"], "hand": ["T1325"]},
               {"deck": ["T001"] * 15})
    _ready_attacker(e, "T1109")
    seen = _attack_drive(
        e, "T1109", "T1325",
        stop=lambda e: "T1325" in _defns(e, "graveyard", 0))
    assert seen["declare"]
    assert "T1325" in _defns(e, "graveyard", 0)
    # 唱えた2ドロー分（手札は T1325 を失い T001 が2枚増える）
    assert _defns(e, "hand", 0).count("T001") == 2
    assert "T1325" not in _defns(e, "hand", 0)


def test_pilot484_copter_no_chance_for_other_race(rules):
    """コプター型: グレートメカオーでない
    クリーチャー（T001）の攻撃では宣言は
    提示されず、T1325 は手札に残る。"""
    e = _build(rules,
               {"bz": ["T001"], "hand": ["T1325"]},
               {"deck": ["T001"] * 15})
    _ready_attacker(e, "T001")
    seen = _attack_drive(
        e, "T001", "T1325",
        stop=lambda e: len(e.zlist("shield", 1)) <= 4)
    assert not seen["declare"]
    assert "T1325" in _defns(e, "hand", 0)


def test_pilot484_copter_smash_burst_still_works(rules):
    """コプター型: バトルゾーンにある時は
    スマッシュ・バーストで呪文面を唱え、
    カードは場に残る（アタック・チャンスの
    declare は場からは提示されない）。"""
    e = _build(rules,
               {"bz": ["T1325"], "hand": []},
               {"deck": ["T001"] * 15})
    _ready_attacker(e, "T1325")
    base = len(e.zlist("hand", 0))
    _attack_drive(
        e, "T1325", "T1325",
        stop=lambda e: len(e.zlist("hand", 0)) >= base + 2)
    assert "T1325" in _defns(e, "bz", 0)
    assert "T1325" not in _defns(e, "graveyard", 0)
    assert len(e.zlist("hand", 0)) >= base + 2


def test_pilot484_grill_attack_chance(rules):
    """グリル型: 自分のワイルド・ベジーズ
    （dm10-035）の攻撃時に手札の T1326 を
    宣言して唱え、そのクリーチャーは
    +6000 されてシールドを2枚ブレイクする。"""
    e = _build(rules,
               {"bz": ["dm10-035"], "hand": ["T1326"]},
               {"deck": ["T001"] * 15})
    _ready_attacker(e, "dm10-035")
    shields0 = len(e.zlist("shield", 1))
    seen = _attack_drive(
        e, "dm10-035", "T1326",
        stop=lambda e: len(e.zlist("shield", 1)) <= shields0 - 2,
        choose_defn="dm10-035")
    assert seen["declare"]
    assert len(e.zlist("shield", 1)) <= shields0 - 2
    assert "T1326" in _defns(e, "graveyard", 0)


def test_pilot484_prin_attack_chance(rules):
    """プリン型: 自分のハンター（T1246）の
    攻撃時に手札の T1327 を宣言して唱え、
    自分のハンターと相手のクリーチャー
    （T001）をバトルさせて破壊する。"""
    e = _build(rules,
               {"bz": ["T1246"], "hand": ["T1327"]},
               {"bz": ["T001"], "deck": ["T001"] * 15})
    _ready_attacker(e, "T1246")
    seen = _attack_drive(
        e, "T1246", "T1327",
        stop=lambda e: "T001" in _defns(e, "graveyard", 1),
        choose_defn="T1246")
    assert seen["declare"]
    assert "T001" in _defns(e, "graveyard", 1)
    assert "T1327" in _defns(e, "graveyard", 0)
    assert "T1246" in _defns(e, "bz", 0)   # 3000 > 2000 で勝つ
