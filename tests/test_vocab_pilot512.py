"""語彙パイロット第512弾:
shield_event_condition（シールドが墓地に
置かれたことを条件にする、pure 2件全件）
— 履歴式 turn_count への kind:
shield_to_graveyard の追加
（defs / schema / エンジン / Rust ソース同期）。

gap 名 shield_event_condition と partial の
注記「シールドゾーンのイベントを表す語彙が
無い」は、「そのターンに自分のシールドが
墓地に置かれたか」を条件式から参照する手段
が無かったため:

- 履歴式 {turn_count: {kind: ...}} に
  shield_to_graveyard を追加。記録は events
  の _record_history が、シールドゾーンから
  墓地への移動（束の下のカードは除く）を
  turn_counters の shield_grave:{player} に
  cid リストで残し（enter_unpaid・第348弾と
  同じ方式）、selectors の _turn_count が
  filter（文明・種族など）つきで数える。
  defs の TURN_COUNT_KINDS と filter の許可
  kind に足し、card.schema.json を再生成
  （差分は kind 列挙の2箇所のみ）。Rust は
  record_history の記録側だけソース同期
  （式の評価は Python 側。cargo が無いため
  再ビルドなし）。
- シールドが手札に加わる（ブレイク等）のは
  「墓地に置かれた」ではないので数えない
  （shield_left との違い）。

対象は pure 2件全件:
- dmx11-025 乾杯の堕天カリイサビラ
  （闇 / コスト5 / パワー6000、proto T1382 型、
  alias dmd08-020 は独立 rejects 行なし）
- dmx11-027 結納の堕天 ノシーレ
  （闇 / コスト4 / パワー4000、proto T1383 型、
  alias なし）。墓地にいる間の誘発は
  zone: graveyard（グールジェネレイドの
  先例）、出すのは play_free {ref: self}。

対象とも real.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml / converted.yaml
のいずれにも未登録（選定段階で実測）。
text は公式行（by_product x11.jsonl）に一致。

センサス（rejects 1,752件）: pure 1,606件 /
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

FORM_KARISA = {
    "id": "dmx11-025", "name": "乾杯の堕天カリイサビラ",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 5, "power": 6000,
    "races": ["エンジェル・コマンド", "アンノイズ"], "mana": 1,
    "text": ("ターンの終わりに、そのターン、自分のシールドが墓地に置かれていた場合、自分の墓地から闇のコマンドを１体新しいシールドとして、自分のシールドゾーンに裏向きにして加えてもよい。\n"
             "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "turn_end"},
         "if": {"cmp": [{"turn_count": {"kind": "shield_to_graveyard",
                                         "owner": "you"}}, ">=", 1]},
         "effect": [{"op": "may", "body": [
             {"op": "move",
              "select": {"zone": "graveyard", "owner": "you",
                         "filter": {"civs": ["darkness"],
                                    "race_has": "コマンド"},
                         "count": 1},
              "to": "shield", "reason": "charge"}]}]}],
    "keywords": ["double_breaker"]}

FORM_NOSHILE = {
    "id": "dmx11-027", "name": "結納の堕天 ノシーレ",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 4, "power": 4000,
    "races": ["エンジェル・コマンド", "アンノイズ"], "mana": 1,
    "text": ("ブロッカー\n"
             "このクリーチャーは攻撃することができない。\n"
             "ターンの終わりに、このクリーチャーが自分の墓地にあり、そのターン中に闇のコマンドが自分のシールドゾーンから墓地に置かれていた場合、このクリーチャーをバトルゾーンに出してもよい。"),
    "abilities": [
        {"kind": "trigger", "zone": "graveyard",
         "when": {"event": "turn_end"},
         "if": {"cmp": [{"turn_count": {"kind": "shield_to_graveyard",
                                         "owner": "you",
                                         "filter": {"civs": ["darkness"],
                                                    "race_has": "コマンド"}}},
                        ">=", 1]},
         "effect": [{"op": "may", "body": [
             {"op": "play_free",
              "select": {"ref": "self", "count": 1}}]}]}],
    "keywords": ["blocker", "cannot_attack"]}

FORMS = {"dmx11-025": FORM_KARISA, "dmx11-027": FORM_NOSHILE}
PROTO_OF = {"dmx11-025": "T1382", "dmx11-027": "T1383"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _zone_defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _answer_default(e, d, yes_players=()):
    """既定回答。yes_no は yes_players に含まれる
    プレイヤーだけ yes、他は no。yes_no が提示された
    プレイヤーを返す（無ければ None）。"""
    keys = [o["key"] for o in d["options"]]
    kind = d["kind"]
    if kind == "yes_no":
        p = d["player"]
        if p in yes_players:
            e.answer([keys.index("yes")] if "yes" in keys else [0])
        else:
            e.answer([keys.index("no")] if "no" in keys else [1])
        return p
    if kind == "block":
        e.answer([keys.index("no_block")] if "no_block" in keys else [0])
    elif kind == "pay_mana":
        e.answer([0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d.get("min", 0))))
    return None


def _settle_to(e, kind, player=None, max_steps=400):
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "game ended unexpectedly"
        if d["kind"] == kind and (player is None or d["player"] == player):
            return d
        _answer_default(e, d)
    raise AssertionError(f"decision {kind} not reached")


def _run_ops(e, ops, you=0):
    """効果を直接実行し、main / attack / yes_no 判断が
    来たら未回答で返す（tests/test_vocab_hist_counters.py
    と同じ形。yes_no はターンの終わりの誘発提示なので、
    ここで既定回答してしまわないよう止める）。"""
    e.s.tasks.append(e._child(ops, {"you": you, "self": None, "vars": {}}))
    for _ in range(200):
        d = e.advance()
        assert d is not None
        if d["kind"] in ("main", "attack", "yes_no"):
            return d
        _answer_default(e, d)
    raise AssertionError("ops did not settle")


def _run_ops_until(e, ops, done, you=0, max_steps=200):
    """効果を直接実行し、done() が真になった時点で止める
    （履歴カウンタの assert を、ターン境界のリセットより
    前に読みたい時用）。"""
    e.s.tasks.append(e._child(ops, {"you": you, "self": None, "vars": {}}))
    for _ in range(max_steps):
        if done():
            return
        d = e.advance()
        assert d is not None
        _answer_default(e, d)
    raise AssertionError("ops did not settle")


def _finish_turn(e, t0, max_steps=400):
    """ターン t0 が終わるまで進める。終わったターンの
    履歴カウンタは prev_counters に退避されるので、
    境界を越えた後はこちらで読む。"""
    for _ in range(max_steps):
        if e.s.turn > t0:
            return
        d = e.advance()
        assert d is not None
        _answer_default(e, d)
    raise AssertionError("turn did not advance")


def _drive_turns(e, yes_players=(0,), max_steps=800):
    """2ターン分進め、yes_no が提示されたプレイヤーの
    一覧を返す。"""
    yes_seen = []
    start_turn = e.s.turn
    for _ in range(max_steps):
        if e.s.turn >= start_turn + 2 or e.s.result is not None:
            break
        d = e.advance()
        if d is None:
            break
        p = _answer_default(e, d, yes_players=yes_players)
        if p is not None:
            yes_seen.append(p)
    return yes_seen


def _prepare_turn(e):
    """p0 のターン1の攻撃判断まで進めて pass する。
    この時点で開始処理（st_start）は済んでいるので、
    以後に起きた移動はそのターンの履歴に残る
    （開始処理より前に流すと履歴がリセットされる）。"""
    d = _settle_to(e, "attack", player=0)
    keys = [o["key"] for o in d["options"]]
    e.answer([keys.index("pass")])


# ---------- parse / validation ----------

def test_pilot512_proto_parse(rules):
    for cid, form in FORMS.items():
        c = proto_card(PROTO_OF[cid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "abilities",
                  "keywords"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[cid], k)
        d = rules.cards[PROTO_OF[cid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot512_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot512_forms_match_json_schema():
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


def test_pilot512_bad_turn_count_forms():
    bad = copy.deepcopy(FORM_KARISA)
    bad["abilities"][0]["if"] = \
        {"cmp": [{"turn_count": {"kind": "bogus", "owner": "you"}},
                 ">=", 1]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_KARISA)
    bad["abilities"][0]["if"] = \
        {"cmp": [{"turn_count": {"kind": "draw", "owner": "you",
                                 "filter": {"types": ["creature"]}}},
                 ">=", 1]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_NOSHILE)
    bad["abilities"][0]["if"]["cmp"][0]["filter"] = {"bogus_key": 1}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot512_karisa_adds_shield_at_turn_end(rules):
    """カリイサビラ型: そのターンに自分のシールドが
    墓地に置かれたら、ターンの終わりに墓地の闇の
    コマンドを新しいシールドとして加えられる。"""
    e = _build(rules,
               {"bz": ["T1382"], "shield": ["T1382"],
                "graveyard": ["T1382"]},
               {})
    _prepare_turn(e)
    _run_ops(e, [{"op": "move",
                  "select": {"zone": "shield", "owner": "you",
                             "count": 1},
                  "to": "graveyard", "reason": "put"}])
    assert _zone_defns(e, "shield", 0) == []
    assert len(e.s.turn_counters.get("shield_grave:0", [])) == 1
    yes = _drive_turns(e)
    assert 0 in yes
    shields = _zone_defns(e, "shield", 0)
    assert shields == ["T1382"]
    sh = e.zlist("shield", 0)[0]
    assert not e.s.cards[sh].face_up   # 新しいシールドは裏向き
    assert _zone_defns(e, "graveyard", 0) == ["T1382"]


def test_pilot512_karisa_no_prompt_when_shield_to_hand(rules):
    """カリイサビラ型: シールドが手札に加わった
    （墓地に置かれていない）ターンには提示されない。"""
    e = _build(rules,
               {"bz": ["T1382"], "shield": ["T1382"],
                "graveyard": ["T1382"]},
               {})
    _prepare_turn(e)
    t0 = e.s.turn
    sh = e.zlist("shield", 0)[0]
    _run_ops_until(e, [{"op": "move",
                        "select": {"zone": "shield", "owner": "you",
                                   "count": 1},
                        "to": "hand", "reason": "put"}],
                   lambda: e.s.cards[sh].zone == "hand")
    _finish_turn(e, t0)
    prev = e.s.prev_counters
    assert prev.get("hist:shield_left:0") == 1
    assert prev.get("shield_grave:0", []) == []
    yes = _drive_turns(e)
    assert 0 not in yes
    assert _zone_defns(e, "shield", 0) == []


def test_pilot512_noshile_enters_from_graveyard(rules):
    """ノシーレ型: 墓地にあり、そのターン中に闇の
    コマンドが自分のシールドゾーンから墓地に
    置かれていたら、ターンの終わりに出せる。"""
    e = _build(rules,
               {"bz": ["T001"], "graveyard": ["T1383"],
                "shield": ["T1382"]},
               {})
    _prepare_turn(e)
    _run_ops(e, [{"op": "move",
                  "select": {"zone": "shield", "owner": "you",
                             "count": 1},
                  "to": "graveyard", "reason": "put"}])
    assert len(e.s.turn_counters.get("shield_grave:0", [])) == 1
    yes = _drive_turns(e)
    assert 0 in yes
    assert "T1383" in _zone_defns(e, "bz", 0)


def test_pilot512_noshile_filter_unmet(rules):
    """ノシーレ型: 墓地に置かれたシールドが闇の
    コマンドでなければ（filter 不一致）提示されない。
    無フィルタの数えでは1件として記録される。"""
    e = _build(rules,
               {"bz": ["T001"], "graveyard": ["T1383"],
                "shield": ["T001"]},
               {})
    _prepare_turn(e)
    t0 = e.s.turn
    sh = e.zlist("shield", 0)[0]
    _run_ops_until(e, [{"op": "move",
                        "select": {"zone": "shield", "owner": "you",
                                   "count": 1},
                        "to": "graveyard", "reason": "put"}],
                   lambda: e.s.cards[sh].zone == "graveyard")
    _finish_turn(e, t0)
    lst = e.s.prev_counters.get("shield_grave:0", [])
    assert len(lst) == 1   # 無フィルタでは1件として記録される
    env = {"you": 0, "self": None, "vars": {}}
    assert not e.filter_match(
        lst[0], {"civs": ["darkness"], "race_has": "コマンド"},
        env=env)   # ただし闇のコマンドではないので filter には合わない
    yes = _drive_turns(e)
    assert 0 not in yes
    assert "T1383" not in _zone_defns(e, "bz", 0)
    assert "T1383" in _zone_defns(e, "graveyard", 0)
