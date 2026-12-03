"""語彙パイロット第481弾: doron_go（ドロン・ゴー、
pure 3件全件）— ドリフト（第266弾の確立形:
破壊時誘発の move {reason: put} ＋ 制限の
常在型5件〔deny enter_bz〕）。

gap 名 doron_go と partial の注記「ドロン・ゴーを
表す語彙が無い」は古い記録で、部品はすべて確立済み:
- ドロン・ゴー本体は登録済み dmd11-005 武闘龍
  カツドン等の形: trigger {when: {event: move,
  from: bz, to: graveyard, reason: destroy,
  subject: self}} → may [move {select: {zone: hand,
  owner: you, filter: {name_has: X, types:
  [exile_creature]}, count: 1}, to: bz,
  reason: put}]。
- 「自分の他の、名前に《X》とあるエグザイル・
  クリーチャーを出すことはできない」は常在型5件
  （hand / graveyard / mana / deck / shield の
  各ゾーン、affects の filter は {name_has: X,
  types: [exile_creature]}、mod {deny: [enter_bz]}、
  チーム・エグザイルの無視は if の否定で表す。
  第266弾で移行済み）。
- ブータンPOP の攻撃時「山札上３枚を見て１枚を
  手札に、残りを墓地」は choose {from_top: 3,
  look: true, count: all, as: pile} ＋ choose
  {ref: pile, count: 1, as: pick} ＋ move の
  確立形（第320・477・480弾）。
- テスタ・ロッサの灼熱ドロン・ゴーは手札誘発
  （zone: hand。登録済み dmrp22-020 の先例）の
  変種: 発生源は手札の自身、誘発条件は名前に
  《テスタ・ロッサ》とある自分のクリーチャーの
  破壊。後段は choose {from_top: 5, count: all,
  as: milled} → move 墓地 → move {ref: milled,
  zone: graveyard, filter: {not_types:
  [exile_creature], name_has: テスタ・ロッサ},
  count: all, as: put_out} → modify grant
  [speed_attacker] → delayed_trigger
  {when: {event: turn_end, player: you}} で
  山札の下へ（第477弾の遅延捕捉の先例）。
- UK パンクの「召喚または『ドロン・ゴー』に
  よって出た時」は、召喚（move レコードの
  reason: summon。無料出場も 112.3g で召喚に
  なる）と、手札からの put（ドロン・ゴーは
  手札からの move {reason: put} が唯一の
  形態）の2誘発に分解する。墓地・マナからの
  put（蘇生系）では誘発しない。

対象は pure 3件全件:
- dm22ex1-071 神豚 ブータンPOP（proto T1315 型。
  alias dmr11-020 / dmr11-020m / dmx25-035 /
  promoy12-053 は独立行なし）
- dm24ex3-rp2tr05 灼熱連鎖 テスタ・ロッサ
  （proto T1316 型。alias dm24rp2-tr05 /
  dmex16-008 / dmr11-s05 は独立行なし）
- dm26rp2-td001 神聖牙 UK パンク（proto T1317 型。
  alias dmr11-v01 は独立行なし）
無色（ゼロ）の支払い文明は civs: [] が正表現
（第314弾の先例: civs: [zero] では _mana_choices
の need が「ゼロ文明のマナでしか払えない」意味に
なり、色マナで play 選択肢自体が出ない。ブータン
POP の partial の civs: [zero] はこの先例で
[] に是正し、UK パンクの partial の [] と揃える）。
対象・alias とも real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階で実測）。

センサス（rejects 1,816件）: pure 1,670件
（944家族）/ multi 128件 / 空 gaps 18件。

注意: conftest を import すると DMSIM_SKIP_CONVERTED
が復活するので scenario.build を直接使う
（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()
ZONES5 = ("hand", "graveyard", "mana", "deck", "shield")


def _restriction(name):
    return [{"kind": "static",
             "affects": {"zone": z, "owner": "you",
                         "filter": {"name_has": name,
                                    "types": ["exile_creature"]}},
             "if": {"not": {"exists": {"zone": ["hand", "bz"],
                                       "owner": "you",
                                       "filter": {"name_has":
                                                  "チーム・エグザイル"}}}},
             "mod": {"deny": ["enter_bz"]}}
            for z in ZONES5]


def _doron_go(name):
    return {"kind": "trigger",
            "when": {"event": "move", "from": "bz", "to": "graveyard",
                     "reason": "destroy", "subject": "self"},
            "effect": [{"op": "may", "body": [
                {"op": "move",
                 "select": {"zone": "hand", "owner": "you",
                            "filter": {"name_has": name,
                                       "types": ["exile_creature"]},
                            "count": 1},
                 "to": "bz", "reason": "put"}]}]}


FORM_BUTAN = {
    "id": "dm22ex1-071", "name": "神豚 ブータンPOP",
    "types": ["creature", "exile_creature"],
    "civs": [],
    "cost": 4, "power": 4000,
    "races": ["アウトレイジMAX", "オラクル"],
    "mana": 1,
    "text": ("このクリーチャーが攻撃する時、自分の山札の上から３枚を"
             "見てもよい。そうしたら、そのうちの１枚を自分の手札に"
             "加え、残りを墓地に置く。\n"
             "ドロン・ゴー：このクリーチャーが破壊された時、名前に"
             "《神豚》とあるエグザイル・クリーチャーを１体、自分の"
             "手札から出してもよい。\n"
             "自分の他の、名前に《神》（ルビ：シェン）とある"
             "エグザイル・クリーチャーを出すことはできない。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [{"op": "may", "body": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you", "from_top": 3,
                         "look": True, "count": "all"},
              "as": "pile"},
             {"op": "choose",
              "select": {"ref": "pile", "zone": "deck", "count": 1},
              "as": "pick"},
             {"op": "move", "select": {"ref": "pick"},
              "to": "hand", "reason": "return"},
             {"op": "move",
              "select": {"ref": "pile", "zone": "deck", "count": "all"},
              "to": "graveyard", "reason": "put"}]}]},
        _doron_go("神豚"),
    ] + _restriction("神")}

_TESTA_PUT = {"op": "move",
              "select": {"ref": "milled",
                         "filter": {"types": ["creature"],
                                    "not_types": ["exile_creature"],
                                    "name_has": "テスタ・ロッサ"},
                         "count": "all"},
              "to": "bz", "reason": "put", "as": "put_out"}

FORM_TESTA = {
    "id": "dm24ex3-rp2tr05", "name": "灼熱連鎖 テスタ・ロッサ",
    "types": ["creature", "exile_creature"],
    "civs": ["fire"],
    "cost": 7, "power": 6000,
    "races": ["アウトレイジMAX"],
    "mana": 1,
    "text": ("W・ブレイカー\n"
             "灼熱ドロン・ゴー：名前に《テスタ・ロッサ》とある自分の"
             "クリーチャーが破壊された時、このクリーチャーを自分の"
             "手札から出してもよい。そうしたら、自分の山札の上から"
             "５枚を墓地に置き、その後、その中から名前に"
             "《テスタ・ロッサ》とあるエグザイルではないクリーチャーを"
             "すべて出す。それらに「スピードアタッカー」を与える。"
             "自分のターンの終わりにそれらを好きな順序で山札の下に"
             "置く。\n"
             "自分の他の、名前に《テスタ・ロッサ》とあるエグザイル・"
             "クリーチャーを出すことはできない。"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger", "zone": "hand",
         "when": {"event": "move", "from": "bz", "to": "graveyard",
                  "reason": "destroy",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "name_has": "テスタ・ロッサ"}}},
         "effect": [{"op": "may", "body": [
             {"op": "move", "select": {"ref": "self"},
              "to": "bz", "reason": "put"},
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you", "from_top": 5,
                         "count": "all"},
              "as": "milled"},
             {"op": "move",
              "select": {"ref": "milled", "count": "all"},
              "to": "graveyard", "reason": "put", "as": "milled"},
             _TESTA_PUT,
             {"op": "modify", "select": {"ref": "put_out"},
              "mod": {"grant": ["speed_attacker"]},
              "duration": "until_next_own_turn_end"},
             {"op": "delayed_trigger",
              "when": {"event": "turn_end", "player": "you"},
              "duration": "until_next_own_turn_end",
              "effect": [{"op": "move",
                          "select": {"ref": "put_out"},
                          "to": "deck", "reason": "put",
                          "position": "bottom", "order": "choose"}]}]}]},
    ] + _restriction("テスタ・ロッサ")}

_UK_EFFECT = [
    {"op": "move",
     "select": {"zone": "graveyard", "owner": "you",
                "filter": {"types": ["creature"],
                           "races": ["オラクル", "アウトレイジ",
                                     "デスパペット"],
                           "cost_le": 7},
                "count": "all"},
     "to": "bz", "reason": "put"}]

FORM_UK = {
    "id": "dm26rp2-td001", "name": "神聖牙 UK パンク",
    "types": ["creature", "exile_creature"],
    "civs": [],
    "cost": 11, "power": 14000,
    "races": ["アウトレイジMAX", "オラクリオン"],
    "mana": 1,
    "text": ("このクリーチャーが召喚または「ドロン・ゴー」によって"
             "出た時、コスト７以下の、オラクルとアウトレイジと"
             "デスパペットをすべて、自分の墓地から出す。\n"
             "T・ブレイカー\n"
             "ドロン・ゴー：このクリーチャーが破壊された時、名前に"
             "《神》とあるエグザイル・クリーチャーを１体、自分の手札"
             "から出してもよい。\n"
             "自分は他の、名前に《神》とあるエグザイル・クリーチャーを"
             "出せない。"),
    "keywords": ["triple_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self",
                  "reason": "summon"},
         "effect": copy.deepcopy(_UK_EFFECT)},
        {"kind": "trigger",
         "when": {"event": "move", "from": "hand", "to": "bz",
                  "subject": "self", "reason": "put"},
         "effect": copy.deepcopy(_UK_EFFECT)},
        _doron_go("神"),
    ] + _restriction("神")}

FORMS = {"dm22ex1-071": FORM_BUTAN,
         "dm24ex3-rp2tr05": FORM_TESTA,
         "dm26rp2-td001": FORM_UK}
PROTO_OF = {"dm22ex1-071": "T1315",
            "dm24ex3-rp2tr05": "T1316",
            "dm26rp2-td001": "T1317"}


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

def test_pilot481_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot481_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot481_invalid_forms():
    bad = copy.deepcopy(FORM_BUTAN)
    bad["abilities"][1]["effect"][0]["body"][0]["select"]["zone"] = \
        "nowhere"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_UK)
    bad["abilities"][0]["when"]["reason"] = "teleport"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _drive(e, play=None, stop=None, limit=1200, choose_defn=None):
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
        if stop and stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot481_butan_doron_go(rules):
    """ブータンPOP型: 破壊されると、手札の同名
    （《神豚》エグザイル＝2枚目の T1315）が
    ドロン・ゴーで出る。"""
    e = _build(rules,
               {"bz": ["T1315"], "hand": ["T1315"]},
               {"hand": ["T056"], "mana": ["T008"] * 3})
    _drive(e, play="T056",
           stop=lambda e: _defns(e, "bz", 0).count("T1315") == 1
           and "T1315" in _defns(e, "graveyard", 0))
    assert "T1315" in _defns(e, "graveyard", 0)   # 1枚目は墓地
    assert _defns(e, "bz", 0).count("T1315") == 1  # 2枚目が出た
    assert "T1315" not in _defns(e, "hand", 0)


def test_pilot481_butan_attack_look(rules):
    """ブータンPOP型: 攻撃時、山札上３枚を見て
    １枚を手札に加え、残りを墓地に置く。"""
    e = _build(rules,
               {"bz": ["T1315"],
                "deck": ["T329", "T008", "T153"]},
               {"deck": ["T001"] * 15})
    # 攻撃宣言まで進める: main では何もせず pass、
    # 攻撃フェーズで T1315 の攻撃を選ぶ
    def stop(e):
        return "T329" in _defns(e, "graveyard", 0) or \
            "T153" in _defns(e, "graveyard", 0)
    for _ in range(1200):
        d = e.advance()
        if d is None or e.s.result is not None or stop(e):
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        atk = [i for i, o in enumerate(d["options"])
               if o["key"].startswith("attack")]
        if atk and any(e.s.cards[d["options"][i]["cid"]].defn
                       == "T1315" for i in atk
                       if "cid" in d["options"][i]):
            e.answer([atk[0]])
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
    grave = _defns(e, "graveyard", 0)
    hand = _defns(e, "hand", 0)
    picked = [dn for dn in ("T329", "T008", "T153") if dn in hand]
    rest = [dn for dn in ("T329", "T008", "T153") if dn in grave]
    assert len(picked) == 1 and len(rest) == 2, (hand, grave)


def test_pilot481_restriction_blocks(rules):
    """制限: T1315 が場にいる間、名前に《神》とある
    エグザイル（T1317）は召喚できず、名前の違う
    エグザイル（T739）と非エグザイルは出せる。"""
    e = _build(rules,
               {"bz": ["T1315"], "hand": ["T1317", "T739", "T001"],
                "mana": ["T005"] * 3 + ["T001"] * 8},
               {"deck": ["T001"] * 15})
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T1317" not in keys
    assert "play:T739" in keys
    assert "play:T001" in keys


def test_pilot481_testa_shakunetsu(rules):
    """テスタ・ロッサ型: 自分の《テスタ・ロッサ》
    （T1318）が破壊されると手札の T1316 が出て、
    山札上５枚を墓地に置き、その中の非エグザイル
    《テスタ・ロッサ》（T1318）にスピードアタッカー
    を与えて出し、自分のターンの終わりに山札の
    下へ戻る。"""
    e = _build(rules,
               {"bz": ["T1318"], "hand": ["T1316", "T011"],
                "mana": ["T005"] * 2,
                "deck": ["T1318", "T001", "T008", "T329", "T153"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="T011", choose_defn="T1318",
           stop=lambda e: "T1318" in _defns(e, "bz", 0)
           and "T1316" in _defns(e, "bz", 0))
    assert "T1316" in _defns(e, "bz", 0)
    assert "T1318" in _defns(e, "bz", 0)   # めくれた分が出た
    cid = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == "T1318")
    kws = e.chars_ro(cid).get("keywords") or []
    assert "speed_attacker" in kws, kws
    grave = _defns(e, "graveyard", 0)
    for dn in ("T001", "T008", "T329", "T153"):
        assert dn in grave, dn   # 残りのめくれた分は墓地
    # ターン終了まで進めると、出した T1318 は山札の下へ
    _drive(e, stop=lambda e: e.s.active == 1)
    assert "T1318" not in _defns(e, "bz", 0)
    assert _defns(e, "deck", 0)[-1] == "T1318"


def test_pilot481_uk_summon_cip(rules):
    """UK パンク型: 召喚して出た時、墓地の
    コスト７以下のオラクル（T1186）／アウトレイジ
    （T915）／デスパペット（T687）をすべて出す。
    コスト８のオラクル（T1034）と対象外種族
    （T001）は残る。"""
    e = _build(rules,
               {"hand": ["T1317"], "mana": ["T001"] * 11,
                "graveyard": ["T1186", "T915", "T687", "T1034",
                              "T001"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1317",
           stop=lambda e: "T687" in _defns(e, "bz", 0))
    bz = _defns(e, "bz", 0)
    for dn in ("T1317", "T1186", "T915", "T687"):
        assert dn in bz, dn
    grave = _defns(e, "graveyard", 0)
    assert "T1034" in grave and "T001" in grave


def test_pilot481_uk_doron_go_entry(rules):
    """UK パンク型: バトルゾーンの T1317 が破壊され、
    そのドロン・ゴーで手札の T1317 が出ると、
    出た時能力（手札からの put の誘発）が働いて
    墓地のアウトレイジ（T915）が出る。"""
    e = _build(rules,
               {"bz": ["T1317"], "hand": ["T1317", "T011"],
                "mana": ["T005"] * 2, "graveyard": ["T915"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="T011", choose_defn="T1317",
           stop=lambda e: "T915" in _defns(e, "bz", 0))
    assert "T915" in _defns(e, "bz", 0)
    assert _defns(e, "bz", 0).count("T1317") == 1
    assert "T1317" in _defns(e, "graveyard", 0)
