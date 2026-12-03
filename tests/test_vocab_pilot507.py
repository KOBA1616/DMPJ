"""語彙パイロット第507弾:
compare_card_cost_to_count（公開したカードの
コストとマナゾーンの枚数を比較する、pure 2件
全件）— ドリフト（filter の cost_le に count
式を渡す形〔dm23ex2-055〕＋exists {ref,
filter} の条件分岐）。

gap 名 compare_card_cost_to_count と partial
の注記「公開したカードの『コスト』とマナ枚数
を比較する式が無い」は古い記録で、部品は
すべて確立済みだった:

- 「自分のマナゾーンにあるカードの枚数以下
  のコスト」は filter の cost_le に
  {count: {zone: mana, owner: you}} を渡す
  形で、dm23ex2-055 深淵なる大地の登録先例
  （notes: 「コスト上限は filter の cost_le
  にマナ枚数の count 式を渡した」）がある。
  公開カードへの条件分岐は choose {from_top:
  1, count: all, reveal: true} で束縛してから
  if {cond: {exists: {ref: top, filter:
  {…, cost_le: {count: …}}}}}（dm24-s03
  バキュームの if＋exists 分岐と同系統）。
- バルガリスクのニンジャ・ストライク宣言は
  登録先例 dm22bd1-017 ハヤブサリュウと同型で、
  partial の構築をそのまま採用。CIP は
  「表向きにしてもよい」＝全体を may で包み、
  該当すれば出す（move {to: bz, reason:
  put}）、そうでなければタップしてマナへ
  （move {to: mana, reason: charge, tapped:
  true}）。
- トリノ・アトムのターン開始誘発は when
  {event: turn_start}＋if {is_turn: you} の
  登録先例形（when {subject: self} 形は
  turn_start イベントに subject が無く
  発火しないことを実測で確認し不採用）。
  「使わない場合、そのカードを
  マナゾーンに置く」は、play_free を辞退／
  条件不成立で公開カードが山札に残ることを
  exists {ref: top, zone: deck}（第169弾の
  ref＋zone 併記）で見てから move {to: mana}
  する後段で受ける。「相手のターンの終わり
  に手札をすべて捨てる」は turn_end 誘発＋
  if {is_turn: opp}（dm23ex2-056 フィオナの
  森の鏡形）。ジャストダイバーは partial の
  誘発形をそのまま採用。

対象は pure 2件全件:
- dm23bd4-005 裏斬隠裏蒼頭 バルガリスク
  （火/自然 / コスト7 / パワー6000 /
  アーマード・ドラゴン, シノビ、proto
  T1373 型、alias dmart17-005 は独立した
  rejects 行なし）
- dm22ex2-015 完全神核トリノ・アトム
  （水/闇/自然 / コスト4 / パワー4703 /
  オリジン, クリエイター、proto T1374 型、
  alias 無し）
対象・alias とも real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階で
実測。canon は両件とも自身と一致することも
確認済み）。text は公式行（by_product）に一致。

本弾で個別に評価して見送った候補:
cast_opponent_spell（「相手は残りを好きな
順序で山札の下に置く」の順序決定者が相手で、
move の order〔解決者が決める〕では表せず
deck_bottom_order_owner と同根）、
reveal_hand（dmrp10-080 は choose {chooser:
random, reveal: true} で書ける見込みだが、
dmex12-dr6 の常在型の公開状態は別機構で
ファミリーが均一に解けない）。

センサス（rejects 1,761件）: pure 1,615件 /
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
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

_DECLARE_BODY = [
    {"op": "play_free", "select": {"ref": "self"}, "as": "ninja"},
    {"op": "delayed_trigger", "when": {"event": "turn_end"},
     "effect": [
         {"op": "move", "select": {"ref": "ninja"},
          "to": "deck", "reason": "put", "position": "bottom"}]}]
_DECLARE_IF = {"cmp": [{"count": {"zone": "mana", "owner": "you"}},
                       ">=", 8]}

FORM_BARUGARISUKU = {
    "id": "dm23bd4-005", "name": "裏斬隠裏蒼頭 バルガリスク",
    "types": ["creature"], "civs": ["fire", "nature"],
    "cost": 7, "power": 6000,
    "races": ["アーマード・ドラゴン", "シノビ"],
    "mana": 1,
    "text": ("ニンジャ・ストライク ８（相手のクリーチャーが攻撃またはブロックした時、自分のマナゾーンにカードが８枚以上あり、その攻撃中に「ニンジャ・ストライク」能力を使っていなければ、このシノビをコストを支払わずに召喚してもよい。そのターンの終わりに、このシノビを山札の下に置く）\n"
             "W・ブレイカー\n"
             "このクリーチャーが出た時、山札の上から１枚目を表向きにしてもよい。それが、自分のマナゾーンにあるカードの枚数以下のコストを持つドラゴン・エレメントなら、出す。そうでなければ、タップしてマナゾーンに置く。"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "declare", "zone": "hand",
         "when": {"event": "attack", "subject": {"owner": "opp"}},
         "if": copy.deepcopy(_DECLARE_IF),
         "effect": copy.deepcopy(_DECLARE_BODY)},
        {"kind": "declare", "zone": "hand",
         "when": {"event": "block", "subject": {"owner": "opp"}},
         "if": copy.deepcopy(_DECLARE_IF),
         "effect": copy.deepcopy(_DECLARE_BODY)},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "may", "body": [
                 {"op": "choose",
                  "select": {"zone": "deck", "owner": "you",
                             "from_top": 1, "count": "all"},
                  "as": "top", "reveal": True},
                 {"op": "if",
                  "cond": {"exists": {
                      "ref": "top",
                      "filter": {
                          "race_has": "ドラゴン",
                          "cost_le": {"count": {"zone": "mana",
                                                 "owner": "you"}}}}},
                  "then": [
                      {"op": "move", "select": {"ref": "top"},
                       "to": "bz", "reason": "put"}],
                  "else": [
                      {"op": "move", "select": {"ref": "top"},
                       "to": "mana", "reason": "charge",
                       "tapped": True}]}]}]}]}

FORM_TORINO = {
    "id": "dm22ex2-015", "name": "完全神核トリノ・アトム",
    "types": ["creature"],
    "civs": ["water", "darkness", "nature"],
    "cost": 4, "power": 4703,
    "races": ["オリジン", "クリエイター"],
    "mana": 1,
    "text": ("ジャストダイバー（このクリーチャーが出た時、次の自分のターンのはじめまで、このクリーチャーは相手に選ばれず、攻撃されない）\n"
             "自分のターンのはじめに、自分の山札の上から１枚目を表向きにする。そのカードのコストが、自分のマナゾーンの枚数以下なら、コストを支払わずに使ってもよい。そのカードのコストが自分のマナゾーンの枚数より大きい場合、または、使わない場合、そのカードをマナゾーンに置く。\n"
             "相手のターンの終わりに、自分の手札をすべて捨てる。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"deny": ["be_chosen", "be_attacked"]},
              "duration": "until_next_own_turn_start"}]},
        {"kind": "trigger",
         "when": {"event": "turn_start"},
         "if": {"is_turn": "you"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you",
                         "from_top": 1, "count": "all"},
              "as": "top", "reveal": True},
             {"op": "if",
              "cond": {"exists": {
                  "ref": "top",
                  "filter": {
                      "cost_le": {"count": {"zone": "mana",
                                             "owner": "you"}}}}},
              "then": [
                  {"op": "may", "body": [
                      {"op": "play_free",
                       "select": {"ref": "top"}}]}]},
             {"op": "if",
              "cond": {"exists": {"ref": "top", "zone": "deck"}},
              "then": [
                  {"op": "move", "select": {"ref": "top"},
                   "to": "mana", "reason": "charge"}]}]},
        {"kind": "trigger",
         "when": {"event": "turn_end"},
         "if": {"is_turn": "opp"},
         "effect": [
             {"op": "discard",
              "select": {"zone": "hand", "owner": "you",
                         "count": "all"}}]}]}

FORMS = {"dm23bd4-005": FORM_BARUGARISUKU,
         "dm22ex2-015": FORM_TORINO}
PROTO_OF = {"dm23bd4-005": "T1373", "dm22ex2-015": "T1374"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _zone_defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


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


# ---------- parse / validation ----------

def _expand_discard(obj):
    """discard op は parse で move {to: graveyard,
    reason: discard} に正規化される（第500弾の
    destroy 展開と同じ照合側展開）。"""
    if isinstance(obj, dict):
        if obj.get("op") == "discard":
            return {"op": "move", "select": obj["select"],
                    "to": "graveyard", "reason": "discard"}
        return {k: _expand_discard(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_expand_discard(v) for v in obj]
    return obj


def test_pilot507_proto_parse(rules):
    for cid, form in FORMS.items():
        c = proto_card(PROTO_OF[cid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "abilities",
                  "keywords"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[cid], k)
        d = rules.cards[PROTO_OF[cid]]
        assert d.abilities[-len(form["abilities"]):] == \
            _expand_discard(form["abilities"])


def test_pilot507_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            _expand_discard(form["abilities"])


def test_pilot507_forms_match_json_schema():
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


def test_pilot507_invalid_forms():
    bad = copy.deepcopy(FORM_BARUGARISUKU)
    bad["abilities"][2]["effect"][0]["body"][1]["cond"][
        "exists"]["filter"]["cost_le"] = {"bogus_expr": 1}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_TORINO)
    bad["abilities"][1]["when"]["event"] = "turn_middle"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot507_barugarisuku_cip_puts_cheap_dragon(rules):
    """バルガリスク型: 出た時、山札の上（T277・
    コスト2のドラゴン。マナ8枚以下）を公開して
    そのまま出す。マナは多色支払いに火＋自然が
    要るため T005（火）混じり。山札は new_game
    でシャッフルされるため、全量同名にして
    上面を制御する。"""
    e = _build(rules,
               {"hand": ["T1373"],
                "mana": ["T005"] + ["T001"] * 7,
                "deck": ["T277"] * 15},
               {"deck": ["T001"] * 15})
    st = _drive(e, play="T1373",
                stop=lambda e: "T277" in _zone_defns(e, "bz", 0))
    assert st.get("played")
    assert "T277" in _zone_defns(e, "bz", 0)
    assert "T1373" in _zone_defns(e, "bz", 0)


def test_pilot507_barugarisuku_cip_non_dragon_to_mana(rules):
    """バルガリスク型: 山札の上がドラゴンでない
    （T008）なら、タップしてマナゾーンに置く。"""
    e = _build(rules,
               {"hand": ["T1373"],
                "mana": ["T005"] + ["T001"] * 7,
                "deck": ["T008"] * 15},
               {"deck": ["T001"] * 15})
    st = _drive(e, play="T1373",
                stop=lambda e: "T008" in _zone_defns(e, "mana", 0))
    assert st.get("played")
    assert "T008" in _zone_defns(e, "mana", 0)
    assert "T008" not in _zone_defns(e, "bz", 0)
    mana_cid = next(c for c in e.zlist("mana", 0)
                    if e.s.cards[c].defn == "T008")
    assert e.s.cards[mana_cid].tapped


def test_pilot507_barugarisuku_cip_expensive_dragon_to_mana(rules):
    """バルガリスク型: ドラゴンでもコストが
    マナ枚数（7）より大きい（T683・コスト10）
    なら出さず、タップしてマナゾーンに置く。"""
    e = _build(rules,
               {"hand": ["T1373"],
                "mana": ["T005"] + ["T001"] * 6,
                "deck": ["T683"] * 15},
               {"deck": ["T001"] * 15})
    st = _drive(e, play="T1373",
                stop=lambda e: "T683" in _zone_defns(e, "mana", 0)
                or "T683" in _zone_defns(e, "bz", 0))
    assert st.get("played")
    assert "T683" in _zone_defns(e, "mana", 0)
    assert "T683" not in _zone_defns(e, "bz", 0)


def test_pilot507_torino_turn_start_uses_revealed_card(rules):
    """トリノ型: 自分のターンのはじめに山札の上
    （T277・コスト2のクリーチャー。マナ3枚
    以下）を公開し、コストを支払わずに使う
    （バトルゾーンに出る）。終了時の手札破棄
    では説明できない形で検証する。"""
    e = _build(rules,
               {"bz": ["T1374"], "mana": ["T001"] * 3,
                "deck": ["T277"] * 15},
               {"deck": ["T001"] * 15})
    st = _drive(e,
                stop=lambda e: "T277" in _zone_defns(e, "bz", 0))
    assert "T277" in _zone_defns(e, "bz", 0)
    assert "T277" not in _zone_defns(e, "mana", 0)


def test_pilot507_torino_turn_start_decline_goes_to_mana(rules):
    """トリノ型: 公開したカード（T277）を使わ
    ないと、そのカードはマナゾーンに置かれる。"""
    e = _build(rules,
               {"bz": ["T1374"], "mana": ["T001"] * 3,
                "deck": ["T277"] * 15},
               {"deck": ["T001"] * 15})
    st = _drive(e, may_yes=False,
                stop=lambda e: "T277" in _zone_defns(e, "mana", 0)
                or "T277" in _zone_defns(e, "bz", 0))
    assert "T277" in _zone_defns(e, "mana", 0)
    assert "T277" not in _zone_defns(e, "bz", 0)


def test_pilot507_torino_turn_start_overcost_goes_to_mana(rules):
    """トリノ型: 公開したカードのコストがマナ
    枚数（3）より大きい（T683・コスト10）なら
    使えず、マナゾーンに置かれる。"""
    e = _build(rules,
               {"bz": ["T1374"], "mana": ["T001"] * 3,
                "deck": ["T683"] * 15},
               {"deck": ["T001"] * 15})
    st = _drive(e,
                stop=lambda e: "T683" in _zone_defns(e, "mana", 0)
                or "T683" in _zone_defns(e, "bz", 0))
    assert "T683" in _zone_defns(e, "mana", 0)
    assert "T683" not in _zone_defns(e, "bz", 0)


def test_pilot507_torino_discards_hand_at_opponent_turn_end(rules):
    """トリノ型: 相手のターンの終わりに、自分の
    手札をすべて捨てる。"""
    e = _build(rules,
               {"bz": ["T1374"], "hand": ["T008"],
                "mana": ["T001"] * 3, "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    st = _drive(e,
                stop=lambda e: "T008" in _zone_defns(e, "graveyard", 0))
    assert "T008" in _zone_defns(e, "graveyard", 0)
