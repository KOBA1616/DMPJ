"""語彙パイロット第485弾: opponent_selects_shield
（自分のシールドを相手に選ばせる、pure 2件
全件）— ドリフト（choose の select
{zone: shield, owner: you, chooser: opp}
の確立形）。

gap 名 opponent_selects_shield と partial の
注記「相手にシールドを選ばせる処理を表す
語彙が無い」は古い記録で、部品はすべて
確立済みだった:
- 「自分のシールドを１枚相手に選ばせる」は
  choose {select: {zone: shield, owner: you,
  chooser: opp, count: 1}, as: pick}。登録済み
  dm23ex3-tr06《「俺」の頂 ライオネル》が
  「自分のシールドを１つ相手に選ばせる」を
  同形で登録済み。
- 選ばれたカードの振り分けは if {exists:
  {ref: pick, zone: shield, filter: ...}}
  の確立形（第483弾のモヒートと同系統）。
  「そうした場合」の接続は may の body に
  両 op を入れる形（第483弾と同形）で、
  イザハヤテの墓地行き＋シールド追加は
  move {zone: deck, from_top: 1, to: shield,
  reason: charge}（ライオネルのシールド化と
  同形）。

対象は pure 2件全件:
- dm30-018 森獣妖精ポニーネイチャー
  （proto T1328 型、alias dm30-018hc。
  partial 骨格＋keywords 完備で CIP を構築）
- dm31-044 貴星虫イザハヤテ
  （proto T1329 型、alias dm31-044hc。
  partial は断片のみのため全面構築）
対象 id は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml /
proto.yaml / converted.yaml のいずれにも
未登録（選定段階で実測）。identity 実測で
canon は各対象自身、aliases は上記 hc のみ。

センサス（rejects 1,804件）: pure 1,658件 /
multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の
作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

FORM_PONY = {
    "id": "dm30-018", "name": "森獣妖精ポニーネイチャー",
    "types": ["creature"],
    "civs": ["nature"],
    "cost": 7, "power": 6000,
    "races": ["スノーフェアリー", "エメラルド・モンスター"],
    "mana": 1,
    "text": ("このクリーチャーをバトルゾーンに出した時、自分の"
             "シールドからカードを１枚相手に選ばせる。その"
             "カードを見て、進化以外のクリーチャーであれば、"
             "バトルゾーンに出してもよい。\nW・ブレイカー"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "shield", "owner": "you",
                         "chooser": "opp", "count": 1},
              "as": "pick"},
             {"op": "if",
              "cond": {"exists": {"ref": "pick", "zone": "shield",
                                  "filter": {
                                      "types": ["creature"],
                                      "not_types": ["evolution"]}}},
              "then": [{"op": "may", "body": [
                  {"op": "move", "select": {"ref": "pick"},
                   "to": "bz", "reason": "put"}]}]}]}]}

FORM_HAYATE = {
    "id": "dm31-044", "name": "貴星虫イザハヤテ",
    "types": ["creature"],
    "civs": ["darkness"],
    "cost": 4, "power": 4000,
    "races": ["パラサイトワーム", "オリジン", "サムライ"],
    "mana": 1,
    "text": ("自分のサムライ・クリーチャーが破壊された時、自分の"
             "シールドゾーンからカードを１枚相手に選ばせ、その"
             "カードを表向きにする。それが進化ではないサムライで"
             "あれば、バトルゾーンに出してもよい。それ以外の"
             "場合、そのカードを墓地に置いてもよい。そうした"
             "場合、自分の山札の上から１枚目を裏向きのまま"
             "シールドに加える。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "from": "bz",
                  "to": "graveyard", "reason": "destroy",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "race_has": "サムライ"}}},
         "effect": [
             {"op": "choose",
              "select": {"zone": "shield", "owner": "you",
                         "chooser": "opp", "count": 1},
              "as": "pick"},
             {"op": "if",
              "cond": {"exists": {"ref": "pick", "zone": "shield",
                                  "filter": {
                                      "race_has": "サムライ",
                                      "not_types": ["evolution"]}}},
              "then": [{"op": "may", "body": [
                  {"op": "move", "select": {"ref": "pick"},
                   "to": "bz", "reason": "put"}]}],
              "else": [{"op": "may", "body": [
                  {"op": "move", "select": {"ref": "pick"},
                   "to": "graveyard", "reason": "put"},
                  {"op": "move",
                   "select": {"zone": "deck", "owner": "you",
                              "from_top": 1},
                   "to": "shield", "reason": "charge"}]}]}]}]}

FORMS = {"dm30-018": FORM_PONY,
         "dm31-044": FORM_HAYATE}
PROTO_OF = {"dm30-018": "T1328",
            "dm31-044": "T1329"}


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

def test_pilot485_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords",
                  "abilities"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot485_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot485_invalid_forms():
    bad = copy.deepcopy(FORM_PONY)
    bad["abilities"][0]["effect"][0]["select"]["zone"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_HAYATE)
    bad["abilities"][0]["effect"][1]["cond"]["exists"]["filter"][
        "bogus_key"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _play_and_resolve(e, play_key, pick_defn, stop, limit=900,
                      target_defn=None):
    """play_key のカードを実行し、choose_cards では
    target_defn が選択肢にあればそれを（呪文の対象）、
    無ければ pick_defn を選び（シールドの選択）、
    yes は yes で答えながら stop(e) まで進める。"""
    picked = {"done": False}
    for _ in range(limit):
        if stop(e):
            return picked
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "main" and play_key in keys:
            e.answer([keys.index(play_key)])
        elif kind == "choose_cards":
            idx = []
            if target_defn:
                idx = [i for i, o in enumerate(d["options"])
                       if "cid" in o
                       and e.s.cards[o["cid"]].defn == target_defn]
            if not idx:
                idx = [i for i, o in enumerate(d["options"])
                       if "cid" in o
                       and e.s.cards[o["cid"]].defn == pick_defn]
                if idx:
                    picked["done"] = True
            if idx:
                e.answer(idx[:max(d.get("min", 0), 1)])
            else:
                e.answer(list(range(d.get("min", 0))))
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
    return picked


def test_pilot485_pony_creature_from_shield(rules):
    """ポニー型: 出た時、相手が選んだシールドの
    T005（進化ではないクリーチャー）を場に出す。"""
    e = _build(rules,
               {"hand": ["T1328"], "mana": ["T001"] * 7,
                "shield": ["T005", "T006"]},
               {"deck": ["T001"] * 15})
    picked = _play_and_resolve(
        e, "play:T1328", "T005",
        stop=lambda e: "T005" in _defns(e, "bz", 0))
    assert picked["done"]
    assert "T005" in _defns(e, "bz", 0)
    assert "T006" in _defns(e, "shield", 0)   # 選ばれなかった方
    assert "T1328" in _defns(e, "bz", 0)


def test_pilot485_pony_spell_stays(rules):
    """ポニー型: 相手が選んだのが呪文（T006）なら
    場には出ず、シールドに残る。"""
    e = _build(rules,
               {"hand": ["T1328"], "mana": ["T001"] * 7,
                "shield": ["T005", "T006"]},
               {"deck": ["T001"] * 15})
    picked = _play_and_resolve(
        e, "play:T1328", "T006",
        stop=lambda e: e.s.step in ("attack", "end")
        and "T1328" in _defns(e, "bz", 0))
    assert picked["done"]
    assert "T006" in _defns(e, "shield", 0)
    assert "T005" in _defns(e, "shield", 0)
    assert "T006" not in _defns(e, "bz", 0)


def _hayate_setup(rules, pick):
    e = _build(rules,
               {"bz": ["T1329", "T655"],
                "shield": ["T930", "T006"],
                "deck": ["T001"] * 15},
               {"hand": ["T056"], "mana": ["T008"] * 3,
                "deck": ["T001"] * 15})
    return e


def test_pilot485_hayate_samurai_from_shield(rules):
    """イザハヤテ型: 自分のサムライ（T655）が
    破壊された時、相手が選んだシールドの
    T930（サムライ）を場に出す。"""
    e = _hayate_setup(rules, "T930")
    # 相手ターンから始まるので、まず自分のターンを送る
    picked = _play_and_resolve(
        e, "play:T056", "T930",
        stop=lambda e: "T930" in _defns(e, "bz", 0),
        target_defn="T655")
    assert "T655" in _defns(e, "graveyard", 0)   # 破壊された
    assert picked["done"]
    assert "T930" in _defns(e, "bz", 0)
    assert "T006" in _defns(e, "shield", 0)


def test_pilot485_hayate_other_to_graveyard_and_shield(rules):
    """イザハヤテ型: 相手が選んだのがサムライ
    でない T006 なら、墓地に置いてもよく、
    そうしたら山札の上から1枚が新しい
    シールドになる（シールド総数は不変）。"""
    e = _hayate_setup(rules, "T006")
    shields0 = len(e.zlist("shield", 0))
    picked = _play_and_resolve(
        e, "play:T056", "T006",
        stop=lambda e: "T006" in _defns(e, "graveyard", 0),
        target_defn="T655")
    assert picked["done"]
    assert "T006" in _defns(e, "graveyard", 0)
    assert len(e.zlist("shield", 0)) == shields0
    assert "T930" in _defns(e, "shield", 0)
