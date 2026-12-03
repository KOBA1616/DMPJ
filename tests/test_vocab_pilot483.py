"""語彙パイロット第483弾: opponent_random_choice
（自分の手札を相手に見ないで選ばせる、
pure 3件全件）— ドリフト（select の
chooser: opp の確立形）。

gap 名 opponent_random_choice と partial の
注記「相手による手札の選択を表す語彙が無い」は
古い記録で、部品はすべて確立済み:
- 「自分の手札を１枚、相手に見ないで選ばせ」は
  select {zone: hand, owner: you, chooser: opp,
  count: 1}（登録済み dm23rp3-065 が
  「自分の手札を１枚、相手に見ないで選ばせ、
  捨てる」を discard {select: {zone: hand,
  owner: you, chooser: opp, count: 1}} で
  登録済み。手札は相手に見えていないので、
  選択は非公開のまま行われる）。
- モヒートの分岐は choose {chooser: opp,
  as: shown} → if {exists: {ref: shown,
  zone: hand, filter: {types: [creature],
  not_types: [evolution]}}} → may [move
  自分のクリーチャーを手札へ → move
  {ref: shown} をバトルゾーンへ] の確立形。
- イッキウチの条件付き S・トリガーは static
  {zone: shield, affects: self, if: {exists:
  {zone: bz, owner: you, filter: {races:
  [ヒューマノイド]}}}, mod: {grant:
  [s_trigger]}}（登録済み dmx11-020
  プリズン・スパークの先例）。「そのカードより
  コストが小さい」は filter の cost_le に
  式 {sum: [{cost_of: {ref: shown}}, -1]}
  （第478弾の cost_of の先例）。

対象は pure 3件全件:
- dmr01-004 ブルー・モヒート（proto T1322 型、
  alias 無し）
- dmr05-031 瞬速チョッパヤ・ドラゴン
  （proto T1323 型、alias 無し。partial 骨格
  ＋keywords 完備で trigger を補完）
- dmr05-063 鬼奥義イッキウチ（proto T1324 型、
  alias 無し）
対象 id は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階
で実測）。

センサス（rejects 1,810件）: pure 1,664件 /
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

FORM_MOJITO = {
    "id": "dmr01-004", "name": "ブルー・モヒート",
    "types": ["creature"],
    "civs": ["water"],
    "cost": 5, "power": 3000,
    "races": ["スプラッシュ・クイーン"],
    "mana": 1,
    "text": ("自分のターンのはじめに、自分の手札を裏向きにして"
             "相手に１枚選ばせ、それをすべてのプレイヤーに見せる。"
             "そのカードが進化ではないクリーチャーであれば、自分の"
             "クリーチャーを１体、バトルゾーンから手札に戻しても"
             "よい。そうした場合、手札から見せたクリーチャーを"
             "バトルゾーンに出す。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "turn_start", "player": "you"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "hand", "owner": "you",
                         "chooser": "opp", "count": 1},
              "as": "shown"},
             {"op": "if",
              "cond": {"exists": {"ref": "shown", "zone": "hand",
                                  "filter": {"types": ["creature"],
                                             "not_types":
                                             ["evolution"]}}},
              "then": [{"op": "may", "body": [
                  {"op": "move",
                   "select": {"zone": "bz", "owner": "you",
                              "filter": {"types": ["creature"]},
                              "count": 1},
                   "to": "hand", "reason": "return"},
                  {"op": "move", "select": {"ref": "shown"},
                   "to": "bz", "reason": "put"}]}]}]}]}

FORM_CHOPPAYA = {
    "id": "dmr05-031", "name": "瞬速チョッパヤ・ドラゴン",
    "types": ["creature"],
    "civs": ["fire"],
    "cost": 5, "power": 11000,
    "races": ["アーマード・ドラゴン", "ハンター"],
    "mana": 1,
    "text": ("スピードアタッカー(このクリーチャーは召喚酔いしない)\n"
             "W・ブレイカー(このクリーチャーはシールドを２枚"
             "ブレイクする)\n"
             "自分のターンの終わりに、このクリーチャーを自分の"
             "手札に戻す。その後、自分の手札を相手に見せずに"
             "１枚選ばせ、それを捨てる。"),
    "keywords": ["speed_attacker", "double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "turn_end", "player": "you"},
         "effect": [
             {"op": "move", "select": {"ref": "self"},
              "to": "hand", "reason": "return"},
             {"op": "move",
              "select": {"zone": "hand", "owner": "you",
                         "chooser": "opp", "count": 1},
              "to": "graveyard", "reason": "discard"}]}]}

FORM_IKKIUCHI = {
    "id": "dmr05-063", "name": "鬼奥義イッキウチ",
    "types": ["spell"],
    "civs": ["fire"],
    "cost": 3,
    "mana": 1,
    "text": ("バトルゾーンに自分のヒューマノイドがある時、この"
             "呪文は「S・トリガー」を得る。\n"
             "自分の手札から相手に１枚見ないで選ばせ、それを"
             "見せる。そのカードよりコストが小さい相手の"
             "クリーチャーを１体破壊する。"),
    "abilities": [
        {"kind": "static", "zone": "shield", "affects": "self",
         "if": {"exists": {"zone": "bz", "owner": "you",
                           "filter": {"races": ["ヒューマノイド"]}}},
         "mod": {"grant": ["s_trigger"]}}],
    "spell": [
        {"op": "choose",
         "select": {"zone": "hand", "owner": "you",
                    "chooser": "opp", "count": 1},
         "as": "shown"},
        {"op": "move",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"],
                               "cost_le": {"sum": [
                                   {"cost_of": {"ref": "shown"}}, -1]}},
                    "count": 1},
         "to": "graveyard", "reason": "destroy"}]}

FORMS = {"dmr01-004": FORM_MOJITO,
         "dmr05-031": FORM_CHOPPAYA,
         "dmr05-063": FORM_IKKIUCHI}
PROTO_OF = {"dmr01-004": "T1322",
            "dmr05-031": "T1323",
            "dmr05-063": "T1324"}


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

def test_pilot483_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power", "races",
                  "mana", "text", "keywords", "abilities", "spell"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]
        if "spell" in form:
            assert d.spell == form["spell"]


def test_pilot483_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]
        if "spell" in form:
            assert d.spell == form["spell"]


def test_pilot483_invalid_forms():
    bad = copy.deepcopy(FORM_MOJITO)
    bad["abilities"][0]["effect"][0]["select"]["chooser"] = "nobody"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_IKKIUCHI)
    bad["spell"][1]["select"]["filter"]["cost_le"] = {"bad_expr": 1}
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


def test_pilot483_mojito_swap(rules):
    """モヒート型: ターンのはじめに相手が手札から
    T005（進化ではないクリーチャー）を選ぶと、
    自分のクリーチャー（T001）を手札に戻して
    T005 を出す。"""
    e = _build(rules,
               {"bz": ["T1322", "T001"], "hand": ["T005", "T523"]},
               {"deck": ["T001"] * 15})
    picks = ["T005", "T001"]  # 相手の選択→戻す対象
    for _ in range(600):
        if "T005" in _defns(e, "bz", 0):
            break
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "choose_cards" and picks:
            want = picks.pop(0)
            idx = [i for i, o in enumerate(d["options"])
                   if e.s.cards[o["cid"]].defn == want]
            assert idx, (want, [e.s.cards[o["cid"]].defn
                                 for o in d["options"]])
            e.answer(idx[:1])
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "T005" in _defns(e, "bz", 0)
    assert "T001" in _defns(e, "hand", 0)   # 戻した分
    assert "T523" in _defns(e, "hand", 0)   # 選ばれなかった呪文
    assert "T1322" in _defns(e, "bz", 0)    # モヒート自身は残る


def test_pilot483_mojito_spell_shown_no_swap(rules):
    """モヒート型: 相手が呪文（T523）を選ぶと
    入れ替えは起きない。"""
    e = _build(rules,
               {"bz": ["T1322", "T001"], "hand": ["T005", "T523"]},
               {"deck": ["T001"] * 15})
    # 選ばせた後は通常のメインへ進む（charge が来たら
    # 誘発は終わっている）
    for _ in range(300):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "choose_cards":
            idx = [i for i, o in enumerate(d["options"])
                   if e.s.cards[o["cid"]].defn == "T523"]
            e.answer(idx[:1])
            break
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    # 攻撃ステップまで進めても入れ替えは起きない
    _drive(e, stop=lambda e: e.s.step == "attack")
    assert "T005" in _defns(e, "hand", 0)
    assert "T001" in _defns(e, "bz", 0)


def test_pilot483_choppaya_return_and_discard(rules):
    """チョッパヤ型: 自分のターンの終わりに
    手札に戻り、相手が選んだ手札１枚（T001）を
    捨てる。"""
    e = _build(rules,
               {"bz": ["T1323"], "hand": ["T001"]},
               {"deck": ["T001"] * 15})
    _drive(e, choose_defn="T001",
           stop=lambda e: e.s.active == 1
           and "T1323" in _defns(e, "hand", 0))
    assert "T1323" in _defns(e, "hand", 0)   # 戻った本体
    assert "T001" in _defns(e, "graveyard", 0)  # 選ばれて捨てた分


def _cast_ikkiuchi(rules, hand, opp_bz):
    e = _build(rules,
               {"hand": hand, "mana": ["T005"] * 3},
               {"bz": opp_bz, "deck": ["T001"] * 15})
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and "play:T1324" in keys:
            e.answer([keys.index("play:T1324")])
            return e
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("唱えられなかった")


def test_pilot483_ikkiuchi_destroy_by_cost(rules):
    """イッキウチ型: 見せたカードよりコストが
    小さい相手のクリーチャーを破壊する。
    見せたのが T1033（コスト10）なら T1319
    （コスト7）は破壊でき、コスト10同士の
    T1033 は対象外。見せたのが T005（コスト3）
    なら T001（コスト2）だけが対象で T1319
    （コスト7）は残る。候補が1体だけの時は
    選択なしで自動解決される。"""
    e = _cast_ikkiuchi(rules, ["T1324", "T1033"],
                       ["T1319", "T1033"])
    # 解決は唱えた直後に完了している
    for _ in range(50):
        if "T1319" in _defns(e, "graveyard", 1):
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "T1319" in _defns(e, "graveyard", 1)
    assert "T1033" in _defns(e, "bz", 1)   # コスト10は対象外で残る

    e = _cast_ikkiuchi(rules, ["T1324", "T005"],
                       ["T001", "T1319"])
    for _ in range(50):
        if "T001" in _defns(e, "graveyard", 1):
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "T001" in _defns(e, "graveyard", 1)
    assert "T1319" in _defns(e, "bz", 1)   # コスト7は範囲外で残る


def test_pilot483_ikkiuchi_s_trigger(rules):
    """イッキウチ型: 自分のヒューマノイド
    （T332）があれば、シールドから S・トリガー
    で唱えられる。なければ唱えられない。"""
    # ある時: 相手の攻撃でシールドがブレイクされ、
    # S・トリガーで唱えて墓地へ行く
    e = _build(rules,
               {"bz": ["T332"], "shield": ["T1324"],
                "hand": ["T001"]},
               {"bz": ["T005"], "deck": ["T001"] * 15})
    cast = {}

    def stop(e):
        return "T1324" in _defns(e, "graveyard", 0)
    for _ in range(1200):
        d = e.advance()
        if d is None or e.s.result is not None or stop(e):
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        atk = [i for i, o in enumerate(d["options"])
               if o["key"].startswith("attack")
               and "cid" in o
               and e.s.cards[o["cid"]].defn == "T005"]
        if kind == "declare_strigger" and "strigger:T1324" in keys:
            cast["used"] = True
            e.answer([keys.index("strigger:T1324")])
        elif atk:
            e.answer([atk[0]])
        elif kind == "choose_cards":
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
    assert cast.get("used")
    assert "T1324" in _defns(e, "graveyard", 0)

    # ない時: S・トリガーは使えずシールドは手札へ
    e = _build(rules,
               {"shield": ["T1324"], "hand": ["T001"]},
               {"bz": ["T005"], "deck": ["T001"] * 15})
    for _ in range(1200):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if "T1324" in _defns(e, "hand", 0):
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        atk = [i for i, o in enumerate(d["options"])
               if o["key"].startswith("attack")
               and "cid" in o
               and e.s.cards[o["cid"]].defn == "T005"]
        if kind == "declare_strigger":
            raise AssertionError("S・トリガーが使えてしまった")
        if atk:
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
    assert "T1324" in _defns(e, "hand", 0)
    assert "T1324" not in _defns(e, "graveyard", 0)
