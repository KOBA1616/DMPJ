"""語彙パイロット第497弾:
delayed_return（ターンの終わりに出した
クリーチャーを山札の下に置く、pure 2件全件）
— ドリフト（play_free の as 束縛＋
delayed_trigger の turn_end 遅延帰還）。

gap 名 delayed_return と partial の注記
「遅延帰還を表す語彙が無い」は古い記録で、
部品はすべて確立済み:

- 「出したクリーチャーをこのターンの
  終わりに山札の下に置く」は play_free
  {as: summoned} ＋ delayed_trigger
  {when: {event: turn_end}, effect:
  [move {ref: summoned, to: deck,
  position: bottom}]}（ニンジャ・ストライク
  の登録形。手札に戻す形は第313弾
  dm23ex3-t01）。
- ジョニーの「下に置いたクリーチャー
  １体につき１枚引く」は move の as 再束縛
  （as: returned）＋ draw {count:
  {count: {ref: returned}}}（束の大きさの
  count は dm22ex1-021 の登録形）。
- ジョニーの攻撃時「ジョーカーズと
  マナゾーンにあるジョーカーズ・カードが
  合計７つ以上」は第121弾の sum（bz と
  マナの race_has count の和）。
  「ブロッカーを持つクリーチャーをすべて
  破壊」は destroy {filter: {keyword:
  blocker}, count: all}。
- ジャシン帝の「そうしたら」は may
  [choose {count: 4, as: ret} → move
  {ref: ret, order: choose}] の後段を
  if {exists: {ref: ret}} で受ける確立形。
  「このターン、相手プレイヤーを攻撃
  できる」は第261弾の mod player_rush:
  true（modify で付与）。

対象は pure 2件全件:
- メラベンチャー・ザ・ジョニー
  （canon は dm26ex4-cho012。rejects 行は
  alias の dm25ex2-008、もう1つの alias
  dm25ex2-chog06 は独立行なし。proto
  T1353 型。partial の civs 空・types の
  evolution 欠落は公式行に合わせて補完）
- promoy24-113 愛の終淵 ジャシン帝
  （proto T1354 型、alias 無し）
対象・alias とも real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録
（選定段階で実測。canon_id(dm25ex2-008)
= dm26ex4-cho012、aliases_for は
[dm25ex2-008, dm25ex2-chog06]）。

センサス（rejects 1,781件）: pure
1,635件 / multi 128件 / 空 gaps 18件。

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

TEXT_J = ("{GS} G・ストライク\n"
          "進化：ジョーカーズ・クリーチャー１体の上に置く。\n"
          "W・ブレイカー\n"
          "このクリーチャーが出た時、ジョーカーズ・クリーチャーを２体まで自分の手札から出し、それらに「スピードアタッカー」を与える。このターンの終わりに、それらを好きな順序で山札の下に置き、こうして下に置いたクリーチャー１体につき、カードを１枚引く。\n"
          "このクリーチャーが攻撃する時、自分の、ジョーカーズとマナゾーンにあるジョーカーズ・カードが合計７つ以上なら、相手の「ブロッカー」を持つクリーチャーをすべて破壊する。")
TEXT_S = ("W・ブレイカー（このクリーチャーはシールドを２つブレイクする）\n"
          "このクリーチャーが出た時、カードを４枚、自分の墓地から好きな順序で山札の下に置いてもよい。そうしたら、名前に《ジャシン》とあるクリーチャーを１体、自分の墓地から出す。このターン、そのクリーチャーは相手プレイヤーを攻撃でき、このターンの終わりに山札の下に置かれる。")

FORM_JOHNNY = {
    "id": "dm26ex4-cho012", "name": "メラベンチャー・ザ・ジョニー",
    "types": ["creature", "evolution"], "civs": ["fire"],
    "cost": 7, "power": 10000, "races": ["ジョーカーズ"],
    "mana": 1, "text": TEXT_J,
    "keywords": ["g_strike", "double_breaker"],
    "evolve_from": {"race_has": "ジョーカーズ"},
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "play_free",
              "select": {"zone": "hand", "owner": "you",
                         "filter": {"types": ["creature"],
                                    "race_has": "ジョーカーズ"},
                         "count": 2, "up_to": True},
              "as": "summoned"},
             {"op": "modify", "select": {"ref": "summoned"},
              "mod": {"grant": ["speed_attacker"]},
              "duration": "end_of_turn"},
             {"op": "delayed_trigger",
              "when": {"event": "turn_end"},
              "effect": [
                  {"op": "move", "select": {"ref": "summoned"},
                   "to": "deck", "reason": "put",
                   "position": "bottom", "order": "choose",
                   "as": "returned"},
                  {"op": "draw",
                   "count": {"count": {"ref": "returned"}}}]}]},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "if": {"cmp": [
             {"sum": [
                 {"count": {"zone": "bz", "owner": "you",
                            "filter": {"race_has": "ジョーカーズ"}}},
                 {"count": {"zone": "mana", "owner": "you",
                            "filter": {"race_has": "ジョーカーズ"}}}]},
             ">=", 7]},
         "effect": [
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "keyword": "blocker"},
                         "count": "all"}}]}]}

FORM_JASHIN = {
    "id": "promoy24-113", "name": "愛の終淵 ジャシン帝",
    "types": ["creature"], "civs": ["water", "darkness", "fire"],
    "cost": 8, "power": 8000, "races": ["アビスロイヤル"],
    "mana": 1, "text": TEXT_S,
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "may", "body": [
                 {"op": "choose",
                  "select": {"zone": "graveyard", "owner": "you",
                             "count": 4},
                  "as": "ret"},
                 {"op": "move", "select": {"ref": "ret"},
                  "to": "deck", "reason": "put",
                  "position": "bottom", "order": "choose",
                  "as": "ret"},
                 {"op": "if", "cond": {"exists": {"ref": "ret"}},
                  "then": [
                      {"op": "play_free",
                       "select": {"zone": "graveyard", "owner": "you",
                                  "filter": {"types": ["creature"],
                                             "name_has": "ジャシン"},
                                  "count": 1},
                       "as": "summoned"},
                      {"op": "modify",
                       "select": {"ref": "summoned"},
                       "mod": {"player_rush": True},
                       "duration": "end_of_turn"},
                      {"op": "delayed_trigger",
                       "when": {"event": "turn_end"},
                       "effect": [
                           {"op": "move",
                            "select": {"ref": "summoned"},
                            "to": "deck", "reason": "put",
                            "position": "bottom"}]}]}]}]}]}

FORMS = {"dm26ex4-cho012": FORM_JOHNNY, "promoy24-113": FORM_JASHIN}
PROTO_OF = {"dm26ex4-cho012": "T1353", "promoy24-113": "T1354"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defn(e, cid):
    return e.s.cards[cid].defn


def _drive(e, play=None, may_yes=True, choose_pref=None, stop=None,
           limit=1500):
    """汎用ドライバ。choose_cards は max 枚まで、
    choose_pref（defn の優先順）で並べ替えて選ぶ。"""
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
        elif kind in ("choose_cards", "order"):
            idxs = list(range(len(keys)))
            if choose_pref:
                rank = {n: i for i, n in enumerate(choose_pref)}
                idxs.sort(key=lambda i: rank.get(
                    _defn(e, d["options"][i]["cid"]), 99))
            n = d.get("max", d.get("min", 0))
            e.answer(sorted(idxs[:n]))
        elif "yes" in keys:
            e.answer([keys.index("yes" if may_yes else "no")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            return
    raise AssertionError("limit reached")


# ---------- parse / validation ----------

def _expanded(abilities):
    """destroy マクロは parse 時に move（reason: destroy）へ
    正規化されるため、照合用に同じ展開をした形を返す。"""
    out = copy.deepcopy(abilities)
    for ab in out:
        eff = ab.get("effect") or []
        for i, op in enumerate(eff):
            if op.get("op") == "destroy":
                eff[i] = {"op": "move", "select": op["select"],
                          "to": "graveyard", "reason": "destroy"}
    return out


def test_pilot497_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords",
                  "abilities", "evolve_from"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.abilities[-len(form["abilities"]):] == \
            _expanded(form["abilities"])


def test_pilot497_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            _expanded(form["abilities"])


def test_pilot497_invalid_forms():
    bad = copy.deepcopy(FORM_JOHNNY)
    bad["abilities"][0]["effect"][1]["duration"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_JASHIN)
    bad["abilities"][0]["effect"][0]["body"][2]["then"][1][
        "mod"]["player_rush"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot497_johnny_cip_and_delayed_return(rules):
    """ジョニー型: 出た時、手札のジョーカーズを
    2体まで出し（スピードアタッカー付き）、
    ターンの終わりにその2体が山札の下へ戻り、
    2枚引く。"""
    e = _build(rules,
               {"hand": ["T1353", "T068", "T068"], "bz": ["T068"],
                "mana": ["T005"] * 7, "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    seen = {}

    def stop(e):
        bz = [_defn(e, c) for c in e.zlist("bz", 0)]
        if bz.count("T068") >= 3 and not seen.get("sa"):
            tops = [c for c in e.bz_tops(0)
                    if _defn(e, c) == "T068"]
            seen["sa"] = any(
                e.permits(c, "attack_summoning_sick") for c in tops)
        deck = [_defn(e, c) for c in e.zlist("deck", 0)]
        return deck.count("T068") >= 2

    _drive(e, play="T1353", stop=stop)
    assert seen.get("sa") is True   # 出した2体にスピードアタッカー
    deck = [_defn(e, c) for c in e.zlist("deck", 0)]
    assert deck[-2:] == ["T068", "T068"] or \
        sorted(deck[-2:]) == ["T068", "T068"]   # 山札の下に2体
    hand = [_defn(e, c) for c in e.zlist("hand", 0)]
    assert hand == ["T001", "T001"]   # 戻した2体につき2枚引く


def _johnny_attack(rules, mana_jokers):
    e = _build(rules,
               {"bz": ["T1353", "T068", "T068", "T068"],
                "mana": ["T068"] * mana_jokers,
                "deck": ["T001"] * 15},
               {"bz": ["T004", "T001"], "deck": ["T001"] * 15})
    attacked = {}
    for _ in range(1200):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "attack" and not attacked \
                and "attack:T1353:player" in keys:
            e.answer([keys.index("attack:T1353:player")])
            attacked["yes"] = True
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
        if attacked and kind == "main":
            break
    assert attacked.get("yes")
    return e


def test_pilot497_johnny_attack_destroys_blockers(rules):
    """ジョニー型: 場4＋マナ3＝合計7以上で攻撃すると、
    相手のブロッカーだけが破壊される。"""
    e = _johnny_attack(rules, 3)
    assert any(_defn(e, c) == "T004"
               for c in e.zlist("graveyard", 1))
    assert any(_defn(e, c) == "T001" for c in e.zlist("bz", 1))


def test_pilot497_johnny_attack_below_threshold(rules):
    """ジョニー型: 合計6では攻撃しても破壊は起きない。"""
    e = _johnny_attack(rules, 2)
    assert any(_defn(e, c) == "T004" for c in e.zlist("bz", 1))
    assert not any(_defn(e, c) == "T004"
                   for c in e.zlist("graveyard", 1))


def test_pilot497_jashin_cip_and_delayed_return(rules):
    """ジャシン帝型: 墓地の4枚を山札の下に戻すと、
    《ジャシン》名のクリーチャーが墓地から出て、
    出たターンにプレイヤーを攻撃でき、ターンの
    終わりに山札の下に置かれる。先攻1ターン目は
    攻撃自体ができないため、後攻（プレイヤー1）の
    ターンで検証する。"""
    e = _build(rules,
               {"deck": ["T001"] * 15},
               {"hand": ["T1354"],
                "mana": ["T874", "T872", "T005"] + ["T001"] * 5,
                "graveyard": ["T001"] * 4 + ["T1355"],
                "deck": ["T001"] * 15})
    seen = {}

    def stop(e):
        return any(_defn(e, c) == "T1355"
                   for c in e.zlist("deck", 1))

    played = False
    for _ in range(1500):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop(e):
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if not played and kind == "main" and "play:T1354" in keys:
            e.answer([keys.index("play:T1354")])
            played = True
        elif kind == "attack" and e.s.active == 1 \
                and not seen.get("rush_checked"):
            seen["rush"] = "attack:T1355:player" in keys
            seen["self_no_rush"] = \
                "attack:T1354:player" not in keys
            seen["rush_checked"] = True
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d.get("min", 0))))
        elif kind in ("choose_cards", "order"):
            idxs = list(range(len(keys)))
            rank = {"T001": 0, "T1355": 1}
            idxs.sort(key=lambda i: rank.get(
                _defn(e, d["options"][i]["cid"]), 99))
            n = d.get("max", d.get("min", 0))
            e.answer(sorted(idxs[:n]))
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert played
    assert seen.get("rush") is True   # 出たターンにプレイヤー攻撃可
    assert seen.get("self_no_rush") is True   # ジャシン帝自身は不可
    deck = [_defn(e, c) for c in e.zlist("deck", 1)]
    assert deck[-1] == "T1355"   # ターン終わりに山札の下へ
    assert deck.count("T001") >= 4   # 先に戻した4枚も下にある


def test_pilot497_jashin_decline_returns_nothing(rules):
    """ジャシン帝型: 4枚戻しを辞退したら、
    墓地からは何も出ない。"""
    e = _build(rules,
               {"hand": ["T1354"],
                "mana": ["T874", "T872", "T005"] + ["T001"] * 5,
                "graveyard": ["T001"] * 4 + ["T1355"],
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1354", may_yes=False,
           stop=lambda e: e.s.active == 1)
    assert any(_defn(e, c) == "T1355"
               for c in e.zlist("graveyard", 0))
    assert not any(_defn(e, c) == "T1355"
                   for c in e.zlist("bz", 0))
