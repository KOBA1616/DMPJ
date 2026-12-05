"""語彙パイロット第508弾:
extremal_cost_selection（コストが一番大きい
カードを選ぶ、pure 2件全件）— セレクタ
extremal への max_cost / min_cost 追加
（defs / schema / エンジンの小拡張）。

gap 名 extremal_cost_selection と partial の
注記「コストが一番大きいカードを選ぶ極値
選択ができない」は、extremal セレクタ
（第162弾: min_power / max_power。候補を
現在パワーの最小／最大だけに絞る）の対に
なるコスト版が無かったため:

- extremal に max_cost / min_cost を追加
  した: defs.py Checker.selector で受理、
  schema.py / card.schema.json の enum に
  追加（生成し直し、差分はその分のみ）、
  selectors.py の extremal 処理はキー
  （power / cost）を値で切り替える。
- ブラック・タッチの「そのコスト以下」は
  filter の cost_le に {cost_of: big} を
  渡す確立形（捨てた手札の as 保持＋
  cost_of 参照は dmex17-cho34 の先例）。
  「相手の手札を見て」は discard の select
  に look: true（dm22-012 の先例）。
- デュエロウ呪文面の「相手は進化ではない
  クリーチャーを好きな数、自身の手札から
  出してもよい」は play_free {player: opp,
  select: {chooser: opp, filter: {types:
  [creature], evolution: false}, count:
  any}}（dm32-019 の play_free player: opp
  先例。「進化ではない」は filter の
  evolution: false が dm32-019 の確立形）。
  「その中でコストが一番大きいクリーチ
  ャー以上のコスト」は cost_of が複数参照
  で最大値を返す仕様（selectors の
  cost_of 実装）を使い、filter の cost_ge
  に {cost_of: put} を渡す。相手が1枚も
  出さなかった場合は exists {ref: put}
  で後段ごと飛ばす。

対象は pure 2件全件:
- dmex15-b064 ブラック・タッチ（闇 /
  コスト5 呪文、proto T1375 型、alias
  dmr22-016 は独立した rejects 行なし）
- dm25ex2-043 夢の兵器 デュエロウ /
  イッツ・ショータイム（水 / クリーチャー
  コスト5・パワー3000 / 呪文コスト8 の
  ツインパクト、proto T1376 型、alias
  無し）
対象・alias とも real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録
（選定段階で実測。canon は両件とも自身と
一致することも確認済み）。text は公式行
（by_product）に一致（ツインパクトの
トップ text は dm22bd3-014 型の併記形）。

センサス（rejects 1,759件）: pure 1,613件 /
multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import json
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

FORM_BLACKTOUCH = {
    "id": "dmex15-b064", "name": "ブラック・タッチ",
    "types": ["spell"], "civs": ["darkness"],
    "cost": 5, "mana": 1,
    "text": ("アタック・チャンス：闇のコマンド（自分の闇のコマンドが攻撃する時、この呪文をコストを支払わずに唱えてもよい）\n"
             "相手の手札を見て、その中からコストが一番大きいカードを１枚選び、捨てさせる。その後、そのコスト以下のクリーチャーを１体、自分の墓地から手札に戻す。"),
    "abilities": [
        {"kind": "declare", "zone": "hand",
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"civs": ["darkness"],
                                         "race_has": "コマンド"}}},
         "effect": [{"op": "play_free",
                     "select": {"ref": "self"}}]}],
    "spell": [
        {"op": "discard",
         "select": {"zone": "hand", "owner": "opp", "look": True,
                    "count": 1, "extremal": "max_cost"},
         "as": "big"},
        {"op": "move",
         "select": {"zone": "graveyard", "owner": "you",
                    "filter": {"types": ["creature"],
                               "cost_le": {"cost_of": "big"}},
                    "count": 1},
         "to": "hand", "reason": "return"}]}

FORM_DUEROW = {
    "id": "dm25ex2-043",
    "name": "夢の兵器 デュエロウ / イッツ・ショータイム",
    "mana": 1,
    "text": ("夢の兵器 デュエロウ: このクリーチャーが出た時、カードを２枚引く。その後、相手はカードを１枚引く。\n"
             "自分の水の呪文を唱えるコストを２少なくする。ただし、コストは０以下にならない。"
             "／イッツ・ショータイム: 相手は進化ではないクリーチャーを好きな数、自身の手札から出してもよい。その後、自分は、その中でコストが一番大きいクリーチャー以上のコストを持つクリーチャーを１体、自分の手札からコストを支払わずに召喚してもよい。"),
    "faces": [
        {"name": "夢の兵器 デュエロウ",
         "types": ["creature"], "civs": ["water"],
         "cost": 5, "power": 3000, "races": ["ジ・アンサー"],
         "abilities": [
             {"kind": "trigger",
              "when": {"event": "move", "to": "bz",
                       "subject": "self"},
              "effect": [{"op": "draw", "count": 2},
                         {"op": "draw", "player": "opp",
                          "count": 1}]},
             {"kind": "static",
              "affects": {"zone": "hand", "owner": "you",
                          "filter": {"types": ["spell"],
                                     "civs": ["water"]}},
              "mod": {"cost": -2, "cost_min": 0}}]},
        {"name": "イッツ・ショータイム",
         "types": ["spell"], "civs": ["water"], "cost": 8,
         "spell": [
             {"op": "play_free", "player": "opp",
              "select": {"zone": "hand", "owner": "opp",
                         "chooser": "opp",
                         "filter": {"types": ["creature"],
                                    "evolution": False},
                         "count": "any"},
              "as": "put"},
             {"op": "if",
              "cond": {"exists": {"ref": "put"}},
              "then": [
                  {"op": "may", "body": [
                      {"op": "play_free",
                       "select": {
                           "zone": "hand", "owner": "you",
                           "filter": {
                               "types": ["creature"],
                               "cost_ge": {"cost_of": "put"}},
                           "count": 1}}]}]}]}]}

FORMS = {"dmex15-b064": FORM_BLACKTOUCH,
         "dm25ex2-043": FORM_DUEROW}
PROTO_OF = {"dmex15-b064": "T1375", "dm25ex2-043": "T1376"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _zone_defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _bz_defns(e, player):
    """バトルゾーンは共有ゾーンなので、持ち主で
    絞ってそのプレイヤーのクリーチャーを数える。"""
    return [e.s.cards[c].defn for c in e.zlist("bz", 0)
            if e.s.cards[c].owner == player]


def _drive(e, play=None, stop=None, may_yes=True, max_steps=1500):
    state = {}
    for _ in range(max_steps):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if play and not state.get("played") and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            state["played"] = True
        elif "yes" in keys and "no" in keys:
            e.answer([keys.index("yes" if may_yes else "no")])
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
    return state


def _expand_discard(obj):
    """discard op は parse で move {to: graveyard,
    reason: discard} に正規化される（第507弾と
    同じ照合側展開）。"""
    if isinstance(obj, dict):
        if obj.get("op") == "discard":
            out = {"op": "move", "select": obj["select"],
                   "to": "graveyard", "reason": "discard"}
            if "as" in obj:
                out["as"] = obj["as"]
            return out
        return {k: _expand_discard(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_expand_discard(v) for v in obj]
    return obj


# ---------- parse / validation ----------

def test_pilot508_proto_parse(rules):
    for cid, form in FORMS.items():
        c = proto_card(PROTO_OF[cid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "abilities",
                  "spell", "keywords", "faces"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[cid], k)
        d = rules.cards[PROTO_OF[cid]]
        if "faces" in form:
            assert len(d.faces) == len(form["faces"])
            for df, ff in zip(d.faces, form["faces"]):
                if "abilities" in ff:
                    assert df.abilities[-len(ff["abilities"]):] == \
                        _expand_discard(ff["abilities"])
                if "spell" in ff:
                    assert df.spell == _expand_discard(ff["spell"])
        else:
            if "abilities" in form:
                assert d.abilities[-len(form["abilities"]):] == \
                    _expand_discard(form["abilities"])
            if "spell" in form:
                assert d.spell == _expand_discard(form["spell"])


def test_pilot508_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        if "faces" in form:
            assert len(d.faces) == len(form["faces"])
            for df, ff in zip(d.faces, form["faces"]):
                if "abilities" in ff:
                    assert df.abilities[-len(ff["abilities"]):] == \
                        _expand_discard(ff["abilities"])
                if "spell" in ff:
                    assert df.spell == _expand_discard(ff["spell"])
        else:
            if "abilities" in form:
                assert d.abilities[-len(form["abilities"]):] == \
                    _expand_discard(form["abilities"])
            if "spell" in form:
                assert d.spell == _expand_discard(form["spell"])


def test_pilot508_forms_match_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    from pathlib import Path
    schema = json.loads(
        (Path(__file__).resolve().parents[1]
         / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in FORMS.values():
        errs = [e.message[:200] for e in
                v.iter_errors(copy.deepcopy(form))][:2]
        assert not errs, errs


def test_pilot508_invalid_forms():
    bad = copy.deepcopy(FORM_BLACKTOUCH)
    bad["spell"][0]["select"]["extremal"] = "max_power_plus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_BLACKTOUCH)
    bad["spell"][1]["select"]["filter"]["cost_le"] = \
        {"bogus_expr": 1}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot508_blacktouch_discards_max_cost_and_returns(rules):
    """ブラック・タッチ型: 相手の手札（T001・
    コスト2／T683・コスト10）からコストが一番
    大きい T683 だけが捨てられ、そのコスト
    以下の自分の墓地のクリーチャー T277
    （コスト2）が手札に戻る。"""
    e = _build(rules,
               {"hand": ["T1375"], "mana": ["T008"] * 5,
                "graveyard": ["T277"], "deck": ["T001"] * 15},
               {"hand": ["T001", "T683"], "deck": ["T001"] * 15})
    st = _drive(e, play="T1375",
                stop=lambda e: "T277" in _zone_defns(e, "hand", 0))
    assert st.get("played")
    assert "T683" in _zone_defns(e, "graveyard", 1)
    assert "T001" in _zone_defns(e, "hand", 1)
    assert "T277" in _zone_defns(e, "hand", 0)


def test_pilot508_blacktouch_return_limited_by_discarded_cost(rules):
    """ブラック・タッチ型: 捨てさせたのが
    コスト2の T001 だけなら、コスト10の
    T683 は墓地から戻せない。"""
    e = _build(rules,
               {"hand": ["T1375"], "mana": ["T008"] * 5,
                "graveyard": ["T683"], "deck": ["T001"] * 15},
               {"hand": ["T001"], "deck": ["T001"] * 15})
    st = _drive(e, play="T1375",
                stop=lambda e: "T001" in _zone_defns(e, "graveyard", 1))
    assert st.get("played")
    assert "T001" in _zone_defns(e, "graveyard", 1)
    assert "T683" in _zone_defns(e, "graveyard", 0)
    assert "T683" not in _zone_defns(e, "hand", 0)


def test_pilot508_duerow_cip_draws(rules):
    """デュエロウ型: 出た時、自分は2枚引き、
    相手は1枚引く。"""
    e = _build(rules,
               {"hand": ["T1376"],
                "mana": ["T077"] + ["T001"] * 4,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    h0 = len(e.zlist("hand", 0))
    h1 = len(e.zlist("hand", 1))
    st = _drive(e, play="T1376:0",
                stop=lambda e: len(e.zlist("hand", 0)) == h0 + 1
                and len(e.zlist("hand", 1)) >= h1 + 1)
    assert st.get("played")
    assert "T1376" in _bz_defns(e, 0)
    assert len(e.zlist("hand", 0)) == h0 + 1   # -1（出した）+2（ドロー）
    assert len(e.zlist("hand", 1)) >= h1 + 1   # 相手の1ドロー（＋ターンドロー）


def test_pilot508_duerow_reduces_water_spell_cost(rules):
    """デュエロウ型: 自分の水の呪文（T241・
    コスト5）は2少なくなり、マナ3枚で
    唱えられる。"""
    e = _build(rules,
               {"bz": ["T1376"], "hand": ["T241"],
                "mana": ["T077"] + ["T001"] * 2,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    st = _drive(e, play="T241",
                stop=lambda e: "T241" in _zone_defns(e, "graveyard", 0))
    assert st.get("played")
    assert "T241" in _zone_defns(e, "graveyard", 0)


def test_pilot508_duerow_spell_face_puts_and_answers(rules):
    """デュエロウ呪文面型: 相手は進化ではない
    クリーチャーを好きな数、手札から出す
    （T001・コスト2と T683・コスト10を出し、
    進化の T058 は候補に出ない）。その後、
    自分はその中で一番大きいコスト（10）
    以上のクリーチャー T683 をコストを
    支払わずに召喚する。"""
    e = _build(rules,
               {"hand": ["T1376", "T683"],
                "mana": ["T077"] + ["T001"] * 7,
                "deck": ["T001"] * 15},
               {"hand": ["T001", "T683", "T058"],
                "deck": ["T001"] * 15})
    played = False
    for _ in range(300):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if "T683" in _bz_defns(e, 0) \
                and "T1376" in _zone_defns(e, "graveyard", 0):
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if not played and kind == "main" \
                and "play:T1376:1" in keys:
            e.answer([keys.index("play:T1376:1")])
            played = True
        elif kind == "choose_cards" and d["player"] == 1:
            assert not any("T058" in k for k in keys)
            e.answer(list(range(len(keys))))   # 全部出す
        elif "yes" in keys and "no" in keys:
            e.answer([keys.index("yes")])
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
    assert sorted(_bz_defns(e, 1)) == ["T001", "T683"]
    assert "T058" in _zone_defns(e, "hand", 1)
    assert _bz_defns(e, 0) == ["T683"]
    assert "T1376" in _zone_defns(e, "graveyard", 0)


def test_pilot508_duerow_no_reduction_without_duerow(rules):
    """対照: デュエロウがいなければ、コスト5の
    T241 はマナ3枚では唱えられない。"""
    e = _build(rules,
               {"hand": ["T241"],
                "mana": ["T077"] + ["T001"] * 2,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    for _ in range(300):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if d["kind"] == "main" and d["player"] == 0:
            keys = [o["key"] for o in d["options"]]
            assert "play:T241" not in keys
            break
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
    else:
        raise AssertionError("main phase not reached")
