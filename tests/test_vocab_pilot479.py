"""語彙パイロット第479弾: next_spell_cost_reduction
（そのターン、次に唱える自分の呪文のコストを
最大N少なくする、pure 3件全件）— ドリフト
（modify ＋ cost_may(once) の確立形）。

gap 名 next_spell_cost_reduction と partial の
注記「次に唱える呪文だけのコスト軽減を表す
語彙が無い」は古い記録で、部品はすべて確立済み:
- 「このターン、次に〜する1回だけ」の任意軽減は
  mod cost_may {amount, min, once: true}。
  登録済み dmex14-060 が「このターン、次に自分が
  召喚するクリーチャーのコストを１少なくしても
  よい」を modify {select: {zone: hand, owner: you,
  filter: {types: [creature]}}, mod: {cost_may:
  {amount: 1, min: 0, once: true}}, duration:
  end_of_turn} で登録済み。本弾は filter を
  types: [spell] に変えた同型。
- once は発生源ごとにターン1回まで（core の
  cost_may:{src} 記録）＝「次に唱える呪文」1回に
  対応する。強制形（「少なくする」）は cost_may
  {must: true} で確認なしに適用される。
- modify は dynamic: true（dmex14-060 の先例
  どおり。解決後に手札に加わった呪文にも及ぶ）。
- 「してもよい」の任意性は cost_may 自体の
  詠唱時の選択（reduce / normal）で行使する
  ため、誘発効果に may は重ねない（may を
  誘発内に置くと決定の割り込みで同一ターン内の
  後続のプレイに使えないことを実測で確認）。
- 誘発側もすべて確立形: 出た時は move to bz、
  アンタップした時は event: untap（登録済み
  dm24ex3-070 の先例）、スペース・チャージは
  第10弾の move to mana ＋文明フィルタ＋
  optional の形。

対象は pure 3件全件:
- dm29-046 魔光人形ドンキノフ（proto T1309 型。
  出た時・任意・最大3・下限1。alias 無し）
- dm23rp2x-035 音愛楽団 ブリーチ（proto T1310 型。
  アンタップ時・強制・最大3・下限0。攻撃時能力は
  partial 構築済み。alias dm23rp2-035 は独立行なし）
- dmr01-080 スペル・セブ・パーロック（proto
  T1311 型。スペース・チャージ：光・任意・最大2・
  下限1。alias 無し）
対象 id は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階
で実測）。

センサス（rejects 1,822件）: pure 1,676件 /
multi 128件 / 空 gaps 18件。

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

_REDUCE = {"op": "modify",
           "select": {"zone": "hand", "owner": "you",
                      "filter": {"types": ["spell"]}},
           "duration": "end_of_turn", "dynamic": True}

FORM_DONKI = {
    "id": "dm29-046", "name": "魔光人形ドンキノフ",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 3, "power": 2000,
    "races": ["デスパペット", "ナイト"],
    "mana": 1,
    "text": "このクリーチャーをバトルゾーンに出した時、そのターン、次に唱える自分の呪文のコストを最大３少なくしてもよい。ただしコストは１より少なくならない。",
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {**_REDUCE,
              "mod": {"cost_may": {"amount": 3, "min": 1,
                                   "once": True}}}]}]}

FORM_BLEACH = {
    "id": "dm23rp2x-035", "name": "音愛楽団 ブリーチ",
    "types": ["creature"], "civs": ["water"],
    "cost": 2, "power": 2000,
    "races": ["マジック・マーメイド"],
    "mana": 1,
    "text": "このクリーチャーが攻撃する時、相手のクリーチャーを１体選ぶ。次の自分のターンのはじめまで、そのクリーチャーは攻撃もブロックもできない。\nこのクリーチャーがアンタップした時、このターン、次に自分が唱える呪文のコストを最大３少なくする。（ただし、コストは０以下にはならない）",
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "modify",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]},
                         "count": 1},
              "mod": {"deny": ["attack_player", "attack_creature",
                               "block"]},
              "duration": "until_next_own_turn_start"}]},
        {"kind": "trigger",
         "when": {"event": "untap", "subject": "self"},
         "effect": [
             {**_REDUCE,
              "mod": {"cost_may": {"amount": 3, "min": 0,
                                   "must": True, "once": True}}}]}]}

FORM_PARLOCK = {
    "id": "dmr01-080", "name": "スペル・セブ・パーロック",
    "types": ["creature"], "civs": ["water"],
    "cost": 5, "power": 4000,
    "races": ["サイバーロード", "エイリアン"],
    "mana": 1,
    "text": "スペース・チャージ：光（自分のマナゾーンに光のカードが置かれた時、このクリーチャーの q 能力を使ってもよい）\nq このターン、次に自分が呪文を唱える時、その呪文を唱えるコストを最大２少なくしてもよい。ただし、コストは１より少なくならない。",
    "abilities": [
        {"kind": "trigger", "optional": True,
         "when": {"event": "move", "to": "mana",
                  "subject": {"owner": "you",
                              "filter": {"civs": ["light"]}}},
         "effect": [
             {"op": "may",
              "body": [
                  {**_REDUCE,
                   "mod": {"cost_may": {"amount": 2, "min": 1,
                                        "once": True}}}]}]}]}

FORMS = {"dm29-046": FORM_DONKI, "dm23rp2x-035": FORM_BLEACH,
         "dmr01-080": FORM_PARLOCK}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _tapped_mana(e, p=0):
    return sum(1 for c in e.zlist("mana", p) if e.s.cards[c].tapped)


# ---------- parse / validation ----------

def test_pilot479_proto_parse(rules):
    for tid, form in (("T1309", FORM_DONKI), ("T1310", FORM_BLEACH),
                      ("T1311", FORM_PARLOCK)):
        c = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "abilities"):
            assert c[k] == form[k], (tid, k)
        d = rules.cards[tid]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot479_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot479_invalid_forms():
    bad = copy.deepcopy(FORM_DONKI)
    bad["abilities"][0]["effect"][0]["mod"] = \
        {"cost_may": {"amount": "3", "once": True}}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DONKI)
    bad["abilities"][0]["effect"][0]["select"] = \
        {"zone": "nowhere", "owner": "you",
         "filter": {"types": ["spell"]}}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _drive(e, play=None, charge=None, may_yes=True, stop=None,
           choose_reduce=True, pay_pick=None, limit=800):
    """play: 実行したい defn（最初に見つけたら実行）。
    charge: マナチャージしたい defn。"""
    played = False
    charged = False
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            return played, charged
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if play and not played and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            played = True
        elif charge and not charged and kind == "charge":
            hit = next((i for i, o in enumerate(d["options"])
                        if "cid" in o
                        and e.s.cards[o["cid"]].defn == charge),
                       None)
            if hit is not None:
                e.answer([hit])
                charged = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif "yes" in keys and may_yes:
            e.answer([keys.index("yes")])
        elif "no" in keys and not may_yes:
            e.answer([keys.index("no")])
        elif "reduce" in keys and choose_reduce:
            e.answer([keys.index("reduce")])
        elif "normal" in keys and not choose_reduce:
            e.answer([keys.index("normal")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            hit = next((i for i, o in enumerate(d["options"])
                        if pay_pick and pay_pick in o["key"]), 0)
            e.answer([hit])
        elif kind == "choose_cards":
            e.answer(list(range(d.get("min", 0))))
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            return played, charged
    raise AssertionError("limit reached")


def test_pilot479_donki_reduces_next_spell(rules):
    """ドンキノフを召喚すると、次に唱える呪文
    （T523・火コスト3）が下限1で唱えられる。
    マナは召喚3＋詠唱1＝4枚タップで足りる
    （軽減なしなら召喚3＋詠唱3＝6枚要る）。"""
    e = _build(rules,
               {"hand": ["T1309", "T523"],
                "mana": ["T008", "T329", "T329", "T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1309", pay_pick="T001,T001,T008",
           stop=lambda e: "T1309" in _defns(e, "bz", 0))
    _drive(e, play="T523",
           stop=lambda e: "T523" in _defns(e, "graveyard", 0))
    assert "T523" in _defns(e, "graveyard", 0)   # 唱えられた
    assert _tapped_mana(e, 0) == 4              # 3＋1（下限1）


def test_pilot479_donki_decline_no_reduction(rules):
    """「最大３少なくしてもよい」の任意性は
    cost_may の詠唱時の選択（reduce / normal）
    で行使する: normal を選ぶと通常コスト3を
    支払う（判別）。軽減の付与自体は出た時に
    modify で行われ、chars の cost_may に載る。"""
    e = _build(rules,
               {"hand": ["T1309", "T523"],
                "mana": ["T008", "T329", "T329", "T001", "T001",
                         "T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1309", pay_pick="T001,T001,T008",
           stop=lambda e: "T1309" in _defns(e, "bz", 0))
    cid = next(c for c in e.zlist("hand", 0)
               if e.s.cards[c].defn == "T523")
    assert e.chars_ro(cid)["cost_may"] != []   # 付与はされている
    _drive(e, play="T523", choose_reduce=False,
           stop=lambda e: "T523" in _defns(e, "graveyard", 0))
    assert "T523" in _defns(e, "graveyard", 0)
    assert _tapped_mana(e, 0) == 6              # 3＋3（軽減なし）


def test_pilot479_donki_once_only(rules):
    """軽減は「次に唱える」1回だけ: 1枚目の
    詠唱で消費し、2枚目は通常コスト（判別は
    chars の cost_may が once 消費で使えない
    ことを _cost_may_avail で観測）。"""
    e = _build(rules,
               {"hand": ["T1309", "T523", "T523"],
                "mana": ["T008", "T329", "T329", "T001", "T001",
                         "T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1309", pay_pick="T001,T001,T008",
           stop=lambda e: "T1309" in _defns(e, "bz", 0))
    _drive(e, play="T523",
           stop=lambda e: "T523" in _defns(e, "graveyard", 0))
    cid = next(c for c in e.zlist("hand", 0)
               if e.s.cards[c].defn == "T523")
    assert e._cost_may_avail(cid) == []   # once 消費済み
    _drive(e, play="T523",
           stop=lambda e: _defns(e, "graveyard", 0).count("T523") >= 2)
    assert _tapped_mana(e, 0) == 7        # 3＋1＋3（2枚目は通常コスト）


def test_pilot479_bleach_untap_forces_reduction(rules):
    """ブリーチがアンタップした時（攻撃→次の
    自分のターンのアンタップ）、次に唱える呪文
    （T241・水コスト5）は強制で3少なく＝2で
    唱えられる。"""
    e = _build(rules,
               {"bz": ["T1310"], "hand": ["T241"],
                "mana": ["T030", "T001", "T001", "T001", "T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    # 攻撃してタップする
    for _ in range(200):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and "attack:T1310:player" in keys:
            e.answer([keys.index("attack:T1310:player")])
            break
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    cid = e.zlist("bz", 0)[0]
    for _ in range(20):   # 攻撃の実行（タップ）まで進める
        if e.s.cards[cid].tapped:
            break
        d = e.advance()
        if d is None:
            break
        e.answer(list(range(d.get("min", 0))))
    assert e.s.cards[cid].tapped
    # 次の自分のターンまで進める（アンタップで誘発）
    _drive(e, play="T241",
           stop=lambda e: "T241" in _defns(e, "graveyard", 0),
           limit=600)
    assert "T241" in _defns(e, "graveyard", 0)
    assert _tapped_mana(e, 0) == 2   # 5－3（強制・下限0）


def test_pilot479_parlock_space_charge(rules):
    """光のカード（T211・単色）をマナチャージ
    するとスペース・チャージが誘発し、次に
    唱える呪文（T557・光コスト3）が下限1で
    唱えられる（マナはチャージした T211 の
    1枚だけ。多色カードはマナにタップして
    置かれるため判別役は単色にする）。"""
    e = _build(rules,
               {"bz": ["T1311"], "hand": ["T211", "T557"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    _drive(e, charge="T211",
           stop=lambda e: "T211" in _defns(e, "mana", 0))
    _drive(e, play="T557",
           stop=lambda e: "T557" in _defns(e, "graveyard", 0))
    assert "T557" in _defns(e, "graveyard", 0)
    assert _tapped_mana(e, 0) == 1   # 3－2→下限1


def test_pilot479_parlock_no_light_no_trigger(rules):
    """光でないカード（T001・自然）のチャージ
    では誘発せず、軽減も付かない（判別）。"""
    e = _build(rules,
               {"bz": ["T1311"], "hand": ["T001", "T557"],
                "mana": ["T001"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    _drive(e, charge="T001",
           stop=lambda e: len(_defns(e, "mana", 0)) >= 2)
    cid = next(c for c in e.zlist("hand", 0)
               if e.s.cards[c].defn == "T557")
    assert e.chars_ro(cid)["cost_may"] == []
