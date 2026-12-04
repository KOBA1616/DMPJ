"""語彙パイロット第462弾: cast_destination_replacement
（pure 2件）— ドリフト（play_free の resolve_to /
resolve_position は第200弾の確立形）。

センサス（rejects 1,857件を取り直し）: pure 1,711件
（962家族）/ multi 128件（121組）/ 空 gaps 18件。
範囲外の内訳: gr_summon 147 / aura 108（範囲外の
指定あり）/ hyperdimensional_zone 105 /
dragheart 45 / psychic_filter 45 /
hyperdimensional_summon 41 / out_of_game 23 /
duelist_link 20 / outside_game 12 / pandora_shift 4。
在範囲の pure 家族はすべて4件以下のロングテール。
第450〜461弾で個別評価して見送った候補群と残置群
（dm27-051 の発生源紐づけ、dmr09-v01 の複合、
broken_shields_no_s_trigger＝発生源紐づけ系）は
覆す根拠が無く再提案しない。本弾で新たに個別評価
して見送った候補: break_all_except（pure 2。
dmr19-s07 は単体では清いが dm24ex3-rp3tr4 は
複合で同型でない）、dual_zone_cost_reduction
（pure 2。2件で数え方が異なる）、hand_trigger /
face_down_mana / repeat_ability /
summon_from_mana / grant 系・lock 系・
replacement 系の各 pure 2（いずれも未確立の機構
または同型でない組）。

選定: cast_destination_replacement（pure 2件）。
gap 名は「唱えた呪文の行き先置換の語彙が無い」と
いう古い記録だが、行き先の指定は第200弾で
play_free の resolve_to / resolve_position として
確立済み（proto T504、ops.py の docstring に用例
そのもの。登録済み real.yaml にも同文面
「唱えた後、墓地に置くかわりに山札の一番下に置く」
の play_free {resolve_to: deck, resolve_position:
bottom} がある）＝第455〜457弾と同じ「注記が古い
ドリフト」の型。対象2件:
- dm23rp1-034 照明魚（水 / コスト4 / パワー5000 /
  種族 マジック・フィッシュ、keywords [blocker]、
  alias なし）。partial は骨格完備（text 公式全文）
  で未解決は本条項のみ。補完は abilities のみ。
- dm23ex2-chog009 魔導管理室 カリヤドネ /
  ハーミット・サークル（ツインパクト。クリーチャー
  面＝水 / コスト14 / パワー10500 / 種族 ムートピア、
  呪文面＝光 / コスト3、mana 1。alias は
  dmrp11-s04 で rejects に独自行なし）。
  partial はクリーチャー面の骨格のみ（text は
  CIP 条項の断片、faces・keywords・abilities
  未記載）。補完あり: faces（両面）＋text（両面の
  公式全文の結合形式）＋keywords＋abilities＋
  呪文面まるごと（第441弾の型）。

形と読み:
- 照明魚の CIP「コスト３以下の呪文を１枚、自分の
  墓地からコストを支払わずに唱えてもよい。それを
  唱えた後、墓地に置くかわりに山札の下に置く」
  = trigger {when: {event: move, to: bz, subject:
  self}, effect: [may [play_free {select: {zone:
  graveyard, owner: you, filter: {types: [spell],
  cost_le: 3}, count: 1}, resolve_to: deck,
  resolve_position: bottom}]]}。T504 の形そのまま
  （違いは選択ゾーンが墓地のみと cost_le: 3）。
- カリヤドネの CIP「３枚まで」は play_free の
  select {count: 3, up_to: true}（1回の選択で
  最大3枚を唱える。登録済み dm26ex1-044 /
  dmrp16-025 の先例どおり単一 play_free で複数枚
  を唱える形）＋同じ resolve_to / resolve_position。
  may は付けない（up_to が任意性を担う）。
- シンパシー「自分の墓地にある呪文１枚につき１
  少なくなる。ただしコストは０以下にならない」
  = static {affects: self, zone: hand, mod: {cost:
  {amount: -1, count: {zone: graveyard, owner: you,
  filter: {types: [spell]}}}, cost_min: 0}}。
  登録済み dm21-020 等の確立形（cost_min は cost の
  中ではなく mod の同階層。count の zone: graveyard
  は dmrp14-093 の先例）。軽減は pay_cost にだけ
  効き、参照用の cost（「コスト３以下」の照合）は
  変わらない（core.py の確立した読み）。
- 呪文面ハーミット・サークル「相手のクリーチャー
  を１体選び、タップする。次の相手のターンのはじめ
  に、そのクリーチャーはアンタップしない」
  = spell [tap {select: {zone: bz, owner: opp,
  filter: {types: [creature]}, count: 1},
  no_untap_next: true}]。登録済み dmsd02-008 と
  同文面・同形（フリーズ形）。

結論はドリフト（追加語彙・エンジン・defs・
スキーマ変更なし。新規の状態フィールドも無い）。
rust_stamp は第445弾起因で stale のまま据え置き
＝Python のみ動作。

identity 実測: 両対象とも canon は自身。
aliases_for: 照明魚 = []、カリヤドネ =
[dmrp11-s04]（partial の source.aliases の記録と
一致。alias に rejects の独自行は無い）。
rule_convert.split: 照明魚は（['blocker'], CIP 文,
[]）＝定型所有はキーワードのみ、カリヤドネは
二面カードのため None（定型所有の対象外）。
対象・alias とも real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階で
照合済み。第456弾の教訓）。

proto: T1280（dm23rp1-034 型）/ T1281
（dm23ex2-chog009 型）。判別役は既存 proto を
流用: T056（コスト3破壊呪文＝唱え対象）/
T117（コスト4強奪呪文＝コスト上限で選べない）/
T001（破壊・タップ対象）/ T030（水マナ）/
T339（光マナ）。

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

# ---------- 照明魚（dm23rp1-034） ----------

NAME_A = "照明魚"
TEXT_A = ("ブロッカー（このクリーチャーをタップして、相手クリーチャーの"
          "攻撃先をこのクリーチャーに変更してもよい）\n"
          "このクリーチャーが出た時、コスト３以下の呪文を１枚、自分の"
          "墓地からコストを支払わずに唱えてもよい。それを唱えた後、"
          "墓地に置くかわりに山札の下に置く。")
TRIGGER_A = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [{"op": "may", "body": [
        {"op": "play_free",
         "select": {"zone": "graveyard", "owner": "you",
                    "filter": {"types": ["spell"], "cost_le": 3},
                    "count": 1},
         "resolve_to": "deck", "resolve_position": "bottom"}]}]}
FORM_A = {"name": NAME_A, "types": ["creature"], "civs": ["water"],
          "cost": 4, "power": 5000, "races": ["マジック・フィッシュ"],
          "mana": 1, "text": TEXT_A, "keywords": ["blocker"],
          "abilities": [TRIGGER_A]}

# ---------- カリヤドネ / ハーミット・サークル（dm23ex2-chog009） ----------

NAME_B = "魔導管理室 カリヤドネ / ハーミット・サークル"
FACE0_TEXT = ("シンパシー：自分の墓地にある呪文（このクリーチャーの"
              "召喚コストは、自分の墓地にある呪文１枚につき１少なく"
              "なる。ただしコストは０以下にならない）\n"
              "このクリーチャーが出た時、コスト３以下の呪文を３枚まで、"
              "自分の墓地からコストを支払わずに唱えてもよい。こうして"
              "唱えた呪文は、唱えた後、墓地のかわりに山札の下に置く。\n"
              "W・ブレイカー")
FACE1_TEXT = ("S・トリガー\n"
              "相手のクリーチャーを１体選び、タップする。次の相手の"
              "ターンのはじめに、そのクリーチャーはアンタップしない。")
TEXT_B = (f"魔導管理室 カリヤドネ: {FACE0_TEXT}／"
          f"ハーミット・サークル: {FACE1_TEXT}")
SYMPATHY_STATIC = {
    "kind": "static", "affects": "self", "zone": "hand",
    "mod": {"cost": {"amount": -1,
                     "count": {"zone": "graveyard", "owner": "you",
                               "filter": {"types": ["spell"]}}},
            "cost_min": 0}}
TRIGGER_B = {
    "kind": "trigger",
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "effect": [{"op": "play_free",
                "select": {"zone": "graveyard", "owner": "you",
                           "filter": {"types": ["spell"], "cost_le": 3},
                           "count": 3, "up_to": True},
                "resolve_to": "deck", "resolve_position": "bottom"}]}
TAP_OP = {"op": "tap",
          "select": {"zone": "bz", "owner": "opp",
                     "filter": {"types": ["creature"]}, "count": 1},
          "no_untap_next": True}
FACES = [
    {"name": "魔導管理室 カリヤドネ",
     "types": ["creature"], "civs": ["water"], "cost": 14,
     "power": 10500, "races": ["ムートピア"],
     "keywords": ["double_breaker"],
     "abilities": [SYMPATHY_STATIC, TRIGGER_B]},
    {"name": "ハーミット・サークル",
     "types": ["spell"], "civs": ["light"], "cost": 3,
     "keywords": ["s_trigger"],
     "spell": [TAP_OP]},
]
FORM_B = {"name": NAME_B, "mana": 1, "text": TEXT_B, "faces": FACES}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


# ---------- parse / validation ----------

def test_pilot462_proto_parse(rules):
    a = proto_card("T1280")
    for k in ("name", "types", "civs", "cost", "power", "races",
              "mana", "text", "keywords", "abilities"):
        assert a[k] == FORM_A[k], k
    parse_card(copy.deepcopy(a), TABLES)
    b = proto_card("T1281")
    assert b["name"] == NAME_B and b["mana"] == 1
    assert b["text"] == TEXT_B
    assert b["faces"] == FACES
    parse_card(copy.deepcopy(b), TABLES)


def test_pilot462_form_parse():
    d = parse_card(copy.deepcopy({"id": "dm23rp1-034", **FORM_A}),
                   TABLES)
    assert TRIGGER_A in d.abilities
    assert d.keywords == ["blocker"]
    d = parse_card(copy.deepcopy({"id": "dm23ex2-chog009", **FORM_B}),
                   TABLES)
    f0, f1 = d.faces
    assert f0.name == "魔導管理室 カリヤドネ"
    assert f0.types == ["creature"] and f0.civs == ["water"]
    assert f0.cost == 14 and f0.power == 10500
    assert SYMPATHY_STATIC in f0.abilities
    assert TRIGGER_B in f0.abilities
    # キーワードは発生源つき static に展開される
    assert {"kind": "static", "affects": "self",
            "mod": {"breaks": 2},
            "keyword": "double_breaker"} in f0.abilities
    assert f1.name == "ハーミット・サークル"
    assert f1.types == ["spell"] and f1.civs == ["light"]
    assert f1.cost == 3
    assert f1.spell == [TAP_OP]


def test_pilot462_def_errors():
    def bad_a(mutate):
        form = {"id": "dmx-x", **copy.deepcopy(FORM_A)}
        mutate(form["abilities"][0]["effect"][0]["body"][0])
        return form

    cases = [
        # resolve_to は既知のゾーンだけ
        bad_a(lambda op: op.update({"resolve_to": "sideboard"})),
        # resolve_position は既知の位置だけ
        bad_a(lambda op: op.update({"resolve_position": "middle"})),
        # select の zone は既知のゾーンだけ
        bad_a(lambda op: op["select"].update({"zone": "sideboard"})),
    ]
    # cost_min を cost の中に入れる形は不可（mod の同階層が正）
    form = {"id": "dmx-x", **copy.deepcopy(FORM_B)}
    form["faces"] = copy.deepcopy(FACES)
    form["faces"][0]["abilities"][0]["mod"] = {
        "cost": {"amount": -1,
                 "count": {"zone": "graveyard", "owner": "you",
                           "filter": {"types": ["spell"]}},
                 "cost_min": 0}}
    cases.append(form)
    # count の filter の未知キー
    form = {"id": "dmx-x", **copy.deepcopy(FORM_B)}
    form["faces"] = copy.deepcopy(FACES)
    form["faces"][0]["abilities"][0]["mod"]["cost"]["count"][
        "filter"].update({"typesx": ["spell"]})
    cases.append(form)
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
            # 選択は上限まで選ぶ（1枚選択では先頭）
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


def _play_and_stop(e, key, may_answer=None, stop=None):
    """key のカードを出し、相手のチャージまで進める。
    may_answer を渡すと CIP の yes_no にその答えで応じる。"""
    st = {"played": False}

    def on_dec(e, d):
        keys = [o["key"] for o in d["options"]]
        if not st["played"] and d["kind"] == "main" \
                and d.get("player") == 0 and key in keys:
            st["played"] = True
            e.answer([keys.index(key)])
            return "ok"
        if may_answer is not None and st["played"] \
                and d["kind"] == "yes_no" and d.get("player") == 0:
            e.answer([keys.index(may_answer)])
            return "ok"
        if st["played"] and d["kind"] == "charge" \
                and d.get("player") == 1:
            return "stop"
        return None

    _drive(e, on_dec)
    assert st["played"]


# ---------- シンパシー（特性コストの読み） ----------

def test_sympathy_pay_cost(rules):
    """墓地の呪文1枚につき pay_cost −1、下限0。
    参照用の cost は不変（「コスト３以下」は元の
    コストで見る）。面を指定しない読みでは面0の
    常在型は引かないので face=0 で読む。"""
    for nspells, want in ((0, 14), (2, 12), (14, 0), (20, 0)):
        e = scenario.build(rules, {
            "p0": {"hand": ["T1281"], "graveyard": ["T056"] * nspells,
                   "deck": ["T001"] * 20},
            "p1": {"deck": ["T001"] * 20},
            "filler": "T002", "seed": 1, "deck_size": 20})
        cid = e.zlist("hand", 0)[0]
        ch = e.chars(cid, face=0)
        assert ch["cost"] == 14
        assert ch["pay_cost"] == want, (nspells, ch["pay_cost"])
        # 呪文面のコストは墓地の呪文数に影響されない
        assert e.chars(cid, face=1)["pay_cost"] == 3


# ---------- 照明魚: CIP の無料唱え＋山札の下 ----------

def _summon_1280(rules, graveyard, may_answer):
    e = scenario.build(rules, {
        "p0": {"hand": ["T1280"], "mana": ["T030"] * 4,
               "graveyard": graveyard, "deck": ["T001"] * 15},
        "p1": {"bz": ["T001"], "deck": ["T001"] * 15},
        "filler": "T002", "seed": 1, "deck_size": 20})
    _play_and_stop(e, "play:T1280", may_answer=may_answer)
    return e


def test_1280_casts_graveyard_spell_to_deck_bottom(rules):
    """本ケース: 墓地のコスト3呪文を唱え、相手の
    クリーチャーを破壊し、呪文は墓地ではなく
    山札の一番下へ置かれる。"""
    e = _summon_1280(rules, ["T056"], "yes")
    assert _tops(e, 0) == ["T1280"]
    assert _tops(e, 1) == []                    # 破壊された
    assert _defns(e, "graveyard", 1) == ["T001"]
    assert _defns(e, "graveyard", 0) == []      # 墓地には戻らない
    deck = _defns(e, "deck", 0)
    assert deck[-1] == "T056"                   # 山札の一番下
    assert deck.count("T056") == 1


def test_1280_may_decline(rules):
    """判別: may を断ると呪文は墓地に残り、
    相手のクリーチャーも破壊されない。"""
    e = _summon_1280(rules, ["T056"], "no")
    assert _defns(e, "graveyard", 0) == ["T056"]
    assert _tops(e, 1) == ["T001"]
    assert "T056" not in _defns(e, "deck", 0)


def test_1280_cost_limit_excludes_cost4(rules):
    """判別: コスト4の呪文は cost_le: 3 で選べない
    （may を受けても唱えられず墓地に残る）。
    コスト3と混在させるとコスト3だけが唱えられる。"""
    e = _summon_1280(rules, ["T117"], "yes")
    assert _defns(e, "graveyard", 0) == ["T117"]
    assert _tops(e, 1) == ["T001"]
    e = _summon_1280(rules, ["T056", "T117"], "yes")
    assert _defns(e, "graveyard", 0) == ["T117"]
    assert _defns(e, "graveyard", 1) == ["T001"]
    assert _defns(e, "deck", 0)[-1] == "T056"


# ---------- カリヤドネ: CIP の3枚まで ----------

def _summon_1281(rules, graveyard, opp_bz, cip_pick=None):
    e = scenario.build(rules, {
        "p0": {"hand": ["T1281"], "mana": ["T030"] * 12,
               "graveyard": graveyard, "deck": ["T001"] * 15},
        "p1": {"bz": opp_bz, "deck": ["T001"] * 15},
        "filler": "T002", "seed": 1, "deck_size": 20})
    st = {"played": False, "picked": False}

    def on_dec(e, d):
        keys = [o["key"] for o in d["options"]]
        if not st["played"] and d["kind"] == "main" \
                and d.get("player") == 0 and "play:T1281:0" in keys:
            st["played"] = True
            e.answer([keys.index("play:T1281:0")])
            return "ok"
        if cip_pick is not None and st["played"] \
                and not st["picked"] and d["kind"] == "choose_cards" \
                and d.get("player") == 0:
            st["picked"] = True
            e.answer(cip_pick)
            return "ok"
        if st["played"] and d["kind"] == "charge" \
                and d.get("player") == 1:
            return "stop"
        return None

    _drive(e, on_dec)
    assert st["played"]
    return e


def test_1281_casts_up_to_three_to_deck_bottom(rules):
    """本ケース: 墓地の呪文5枚から3枚まで唱え、
    相手のクリーチャー3体を破壊。唱えた3枚は
    山札の一番下へ、残り2枚は墓地に残る。
    召喚コストはシンパシーで 14−5＝9（マナ12で
    支払える範囲）。"""
    e = _summon_1281(rules, ["T056"] * 5, ["T001"] * 3)
    assert _tops(e, 0) == ["T1281"]
    assert _tops(e, 1) == []
    assert sorted(_defns(e, "graveyard", 1)) == ["T001"] * 3
    assert _defns(e, "graveyard", 0) == ["T056"] * 2
    deck = _defns(e, "deck", 0)
    assert deck[-3:] == ["T056"] * 3
    assert deck.count("T056") == 3


def test_1281_cost_limit_and_zero_pick(rules):
    """判別: コスト4の呪文は3枚の枠でも選べない。
    up_to なので0枚選ぶこともできる（何も唱えない）。"""
    e = _summon_1281(rules, ["T056", "T056", "T117"], ["T001"] * 3)
    assert _defns(e, "graveyard", 0) == ["T117"]   # コスト4は残る
    assert sorted(_defns(e, "graveyard", 1)) == ["T001"] * 2
    assert _tops(e, 1) == ["T001"]                 # 2体だけ破壊
    assert _defns(e, "deck", 0)[-2:] == ["T056"] * 2
    e = _summon_1281(rules, ["T056"] * 3, ["T001"] * 3, cip_pick=[])
    assert _defns(e, "graveyard", 0) == ["T056"] * 3
    assert _tops(e, 1) == ["T001"] * 3
    assert "T056" not in _defns(e, "deck", 0)


# ---------- ハーミット・サークル: フリーズ ----------

def test_1281_spell_face_freezes_one_turn(rules):
    """呪文面: 相手のクリーチャー1体をタップし、
    次の相手のターンのはじめにはアンタップしない
    （その次の相手のターンにはアンタップする）。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T1281"], "mana": ["T339"] * 3,
               "deck": ["T001"] * 15},
        "p1": {"bz": ["T001"], "deck": ["T001"] * 15},
        "filler": "T002", "seed": 1, "deck_size": 20})
    target = e.bz_tops(1)[0]
    st = {"played": False}
    snaps = {}

    def on_dec(e, d):
        keys = [o["key"] for o in d["options"]]
        if not st["played"] and d["kind"] == "main" \
                and d.get("player") == 0 and "play:T1281:1" in keys:
            st["played"] = True
            e.answer([keys.index("play:T1281:1")])
            return "ok"
        if st["played"] and d["kind"] == "charge" \
                and d.get("player") == 1:
            snaps[e.s.turn] = e.s.cards[target].tapped
            if e.s.turn >= 4:
                return "stop"
        return None

    _drive(e, on_dec)
    assert st["played"]
    assert snaps[2] is True     # 次の相手のターン: 凍結
    assert snaps[4] is False    # その次はアンタップする
    assert _defns(e, "graveyard", 0) == ["T1281"]  # 呪文は墓地へ
