"""語彙パイロット第480弾: per_civilization_selection
（山札の上から５枚を見て、各文明のクリーチャーを
１体ずつ出す、pure 3件全件）— ドリフト
（文明ごとの if {exists} ＋ may [play_free] への分解）。

gap 名 per_civilization_selection と partial の
注記「文明ごとに１体ずつ選ぶ処理を表す語彙が無い」
は古い記録で、部品はすべて確立済み:
- 山札上５枚の束縛は choose {select: {zone: deck,
  owner: you, from_top: 5, look: true, count: all},
  as: pile}。
- 「各文明１体ずつ」は文明ごとの
  if {exists: {ref: pile, zone: deck, filter:
  {types: [creature], civs: [X], cost_le: N}}}
  → may [play_free {select: {ref: pile, ...,
  count: 1}}] への分解。登録済み dm26rp3-s011
  （輪廻虹災の呪文面）が同型で、dm24bd1-007 は
  「各文明１枚ずつ」を文明ごとの select ５回に
  分解した先例。
- 残りの処理: 山札の下へは move {ref: pile,
  to: deck, position: bottom, order: choose}、
  手札へは move {ref: pile, to: hand}。
- 「こうして出したクリーチャー」への付与は
  play_free の as 束縛＋ modify {select:
  {ref: put_out}, mod: {grant: [...]},
  duration: until_next_own_turn_start}
  （出した対象への modify は dmex06-022 の
  ref: summoned 先例と同型）。

対象は pure 3件全件:
- dm26ex2-mc007 天罪堕将 アルカクラウン
  （proto T1312 型。alias dmbd01-003 は独立行なし）
- dm26ex3-014 邪帝類五龍目 ドミティウス
  （proto T1313 型。alias dmex16-032 / dmr14-s05 /
  promoy15-062 は独立行なし）
- dm25ex3-td10 ジョー！ジョー！友ジョー！
  （proto T1314 型。alias dmex15-b011 は独立行なし。
  マナゾーンからの手札回収誘発は partial 構築済み）
対象 id は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階
で実測）。

センサス（rejects 1,819件）: pure 1,673件 /
multi 128件 / 空 gaps 18件。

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
CIVS = ["light", "water", "darkness", "fire", "nature"]


def _civ_block(civ, cap, grant=False):
    sel = {"ref": "pile", "zone": "deck",
           "filter": {"types": ["creature"], "civs": [civ],
                      "cost_le": cap},
           "count": 1}
    body = [{"op": "play_free", "select": sel}]
    if grant:
        body[0] = {**body[0], "as": "put_out"}
        body.append(
            {"op": "modify", "select": {"ref": "put_out"},
             "mod": {"grant": ["speed_attacker", "slayer",
                               "blocker"]},
             "duration": "until_next_own_turn_start"})
    return {"op": "if",
            "cond": {"exists": {"ref": "pile", "zone": "deck",
                                "filter": {"types": ["creature"],
                                           "civs": [civ],
                                           "cost_le": cap}}},
            "then": [{"op": "may", "body": body}]}


def _choose_pile():
    return {"op": "choose",
            "select": {"zone": "deck", "owner": "you",
                       "from_top": 5, "look": True,
                       "count": "all"},
            "as": "pile"}


def _cip_effect(cap):
    return ([_choose_pile()]
            + [_civ_block(c, cap) for c in CIVS]
            + [{"op": "move",
                "select": {"ref": "pile", "zone": "deck",
                           "count": "all"},
                "to": "deck", "reason": "put",
                "position": "bottom", "order": "choose"}])


_CIP_TEXT = ("T・ブレイカー\n"
             "このクリーチャーが出た時、自分の山札の上から５枚を見る。"
             "その中から、コスト７以下の各文明のクリーチャーを１体ずつ選び、"
             "出してもよい。その後、残りを好きな順序で山札の下に置く。")

FORM_CROWN = {
    "id": "dm26ex2-mc007", "name": "天罪堕将 アルカクラウン",
    "types": ["creature"],
    "civs": ["light", "darkness", "nature"],
    "cost": 9, "power": 12000,
    "races": ["エンジェル・コマンド", "デーモン・コマンド",
              "ロスト・クルセイダー"],
    "mana": 1, "text": _CIP_TEXT, "keywords": ["triple_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": _cip_effect(7)}]}

FORM_DOMITIUS = {
    "id": "dm26ex3-014", "name": "邪帝類五龍目 ドミティウス",
    "types": ["creature"], "civs": ["nature"],
    "cost": 9, "power": 12000,
    "races": ["ジュラシック・コマンド・ドラゴン"],
    "mana": 1, "text": _CIP_TEXT, "keywords": ["triple_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": _cip_effect(7)}]}

FORM_YUJO = {
    "id": "dm25ex3-td10", "name": "ジョー！ジョー！友ジョー！",
    "types": ["spell"],
    "civs": ["light", "water", "darkness", "fire", "nature"],
    "cost": 9, "mana": 1,
    "text": ("自分のターンのはじめに、この呪文が自分のマナゾーンにあれば、"
             "手札に戻してもよい。\n"
             "自分の山札の上から５枚を見る。その中から、コスト９以下の"
             "クリーチャーを各文明１体ずつ出してもよい。その後、残りを"
             "手札に加える。次の自分のターンのはじめまで、こうして出した"
             "クリーチャーに「スピードアタッカー」と「スレイヤー」と"
             "「ブロッカー」を与える。"),
    "abilities": [
        {"kind": "trigger", "zone": "mana",
         "when": {"event": "turn_start", "player": "you"},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move", "select": {"ref": "self"},
                   "to": "hand", "reason": "return"}]}]}],
    "spell": ([_choose_pile()]
              + [_civ_block(c, 9, grant=True) for c in CIVS]
              + [{"op": "move",
                  "select": {"ref": "pile", "zone": "deck",
                             "count": "all"},
                  "to": "hand", "reason": "return"}])}

FORMS = {"dm26ex2-mc007": FORM_CROWN,
         "dm26ex3-014": FORM_DOMITIUS,
         "dm25ex3-td10": FORM_YUJO}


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

def test_pilot480_proto_parse(rules):
    for tid, form in (("T1312", FORM_CROWN),
                      ("T1313", FORM_DOMITIUS)):
        c = proto_card(tid)
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords",
                  "abilities"):
            assert c[k] == form[k], (tid, k)
        d = rules.cards[tid]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]
    c = proto_card("T1314")
    form = FORM_YUJO
    for k in ("name", "types", "civs", "cost", "mana", "text",
              "abilities", "spell"):
        assert c[k] == form[k], ("T1314", k)
    d = rules.cards["T1314"]
    assert d.abilities[-len(form["abilities"]):] == \
        form["abilities"]
    assert d.spell == form["spell"]


def test_pilot480_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]
        if "spell" in form:
            assert d.spell == form["spell"]


def test_pilot480_invalid_forms():
    bad = copy.deepcopy(FORM_CROWN)
    bad["abilities"][0]["effect"][0]["select"]["zone"] = "nowhere"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_YUJO)
    bad["spell"][1]["cond"]["exists"]["filter"]["civs"] = ["plasma"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _drive(e, play=None, stop=None, limit=800):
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
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot480_crown_summons_per_civ(rules):
    """アルカクラウン型: 山札上５枚（光 T339 / 闇 T127 /
    火 T329 / 自然 T001 / 呪文 T523）から各文明の
    クリーチャーを１体ずつ出し、残りの呪文は
    山札の一番下へ（水は５枚に無いので出ない）。"""
    e = _build(rules,
               {"hand": ["T1312"],
                "mana": ["T211", "T008"] + ["T001"] * 7,
                "deck": ["T339", "T127", "T329", "T001", "T523"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1312",
           stop=lambda e: "T523" in _defns(e, "deck", 0)
           and len(_defns(e, "bz", 0)) >= 5)
    bz = _defns(e, "bz", 0)
    for dn in ("T1312", "T339", "T127", "T329", "T001"):
        assert dn in bz, dn
    assert "T523" not in bz
    deck = _defns(e, "deck", 0)
    assert deck[-1] == "T523"   # 残りは山札の一番下


def test_pilot480_yujo_summons_grants_and_rest_to_hand(rules):
    """友ジョー型: 山札上５枚（光 T339 / 水 T153 /
    闇 T127 / 火 T329 / 呪文 T523）から各文明
    １体ずつ出し、出したクリーチャーには
    スピードアタッカー等が付き、残りの呪文は
    手札に加わる。"""
    e = _build(rules,
               {"hand": ["T1314"],
                "mana": ["T211", "T030", "T008", "T329"]
                        + ["T001"] * 5,
                "deck": ["T339", "T153", "T127", "T329", "T523"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1314",
           stop=lambda e: "T523" in _defns(e, "hand", 0)
           and len(_defns(e, "bz", 0)) >= 4)
    bz = _defns(e, "bz", 0)
    for dn in ("T339", "T153", "T127", "T329"):
        assert dn in bz, dn
    assert "T523" in _defns(e, "hand", 0)   # 残りは手札へ
    cid = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == "T339")
    kws = e.chars_ro(cid).get("keywords") or []
    for kw in ("speed_attacker", "slayer", "blocker"):
        assert kw in kws, (kw, kws)
