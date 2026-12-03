"""語彙パイロット第488弾:
infinite_spell_cost_for_opponent
（相手の呪文を唱えるコストは無限、
pure 2件全件）— ドリフト（常在型の
cost mod の確立形で無限を受ける）。

gap 名 infinite_spell_cost_for_opponent
と partial の注記「コストを無限にする
効果を表す語彙が無い」は古い記録で、
部品は確立済みだった:
- 「相手の呪文を唱えるコストはN多く
  なる」は static {affects: {owner: opp,
  zone: hand, filter: {types: [spell]}},
  mod: {cost: N}} の確立形（登録済み
  dmbd17-teki005 の cost: 2、dmd19-020
  の {amount: 1, count: ...} 先例）。
- 「無限」はその N に到達可能なマナ
  総量（山札枚数が上限）をはるかに
  上回る 9999 を置いて受ける。支払いは
  常に不可能になり、コストを支払わずに
  唱える効果はコスト自体を経由しない
  ので妨げない（無限コストのルール
  どおり。deny: [cast] で置き換えると
  無料唱えまで妨げてしまうので採らない）。

対象は pure 2件全件:
- dm23ex1-043 戦武の無限皇 ジャッキー /
  「俺たちの夢は終わらねぇ！」
  （proto T1336 型、alias dm22ex1-065 /
  dmbd17-001 は独立行なし。呪文面は
  may [play_free] ＋ force_battle の
  確立形）
- dmex16-007 無限皇 ジャッキー
  （proto T1337 型、alias dmr10-v02 は
  独立行なし。partial 骨格＋攻撃時誘発
  完備で常在型を補完）
対象・alias とも real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録
（選定段階で実測）。

センサス（rejects 1,798件）: pure 1,652件
/ multi 128件 / 空 gaps 18件。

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

STATIC_INF = {"kind": "static",
              "affects": {"owner": "opp", "zone": "hand",
                          "filter": {"types": ["spell"]}},
              "mod": {"cost": 9999}}

FORM_JACKY = {
    "id": "dm23ex1-043",
    "faces": [
        {"name": "戦武の無限皇 ジャッキー",
         "types": ["creature"], "civs": ["water"],
         "cost": 6, "power": 6000,
         "races": ["アウトレイジMAX"], "mana": 1,
         "text": ("W・ブレイカー（このクリーチャーはシールドを"
                  "２つブレイクする）\n相手の呪文を唱えるコストは"
                  "無限のマナを必要とする。"),
         "keywords": ["double_breaker"],
         "abilities": [copy.deepcopy(STATIC_INF)]},
        {"name": "「俺たちの夢は終わらねぇ！」",
         "types": ["spell"], "civs": ["fire"],
         "cost": 6, "mana": 1,
         "text": ("S・トリガー\nコスト８以下のアウトレイジ・"
                  "クリーチャーを１体、自分の手札から出して"
                  "もよい。その後、相手のクリーチャーを１体"
                  "選んでもよい。そうしたら、この２体を"
                  "バトルさせる。"),
         "keywords": ["s_trigger"],
         "spell": [
             {"op": "may", "body": [
                 {"op": "play_free",
                  "select": {"zone": "hand", "owner": "you",
                             "filter": {
                                 "types": ["creature"],
                                 "race_has": "アウトレイジ",
                                 "cost_le": 8},
                             "count": 1},
                  "as": "put_out"}]},
             {"op": "if",
              "cond": {"exists": {"ref": "put_out",
                                  "zone": "bz"}},
              "then": [{"op": "may", "body": [
                  {"op": "force_battle",
                   "a": {"ref": "put_out"},
                   "b": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]},
                         "count": 1}}]}]}]}],
    "mana": 1,
    "text": ("戦武の無限皇 ジャッキー: W・ブレイカー（この"
             "クリーチャーはシールドを２つブレイクする）／"
             "相手の呪文を唱えるコストは無限のマナを必要と"
             "する。 ／ 「俺たちの夢は終わらねぇ！」: "
             "S・トリガー／コスト８以下のアウトレイジ・"
             "クリーチャーを１体、自分の手札から出しても"
             "よい。その後、相手のクリーチャーを１体選んで"
             "もよい。そうしたら、この２体をバトルさせる。")}

FORM_MUGEN = {
    "id": "dmex16-007", "name": "無限皇 ジャッキー",
    "types": ["creature"],
    "civs": ["water", "fire"],
    "cost": 8, "power": 8000,
    "races": ["アウトレイジMAX"],
    "mana": 1,
    "text": ("スピードアタッカー\nW・ブレイカー\n"
             "このクリーチャーが攻撃する時、自分の山札の"
             "上から１枚目を墓地に置いてもよい。そのカードが"
             "進化ではないアウトレイジなら出す。\n"
             "相手の呪文を唱えるコストは無限のマナを"
             "必要とする。"),
    "keywords": ["speed_attacker", "double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "may", "body": [
                 {"op": "move",
                  "select": {"zone": "deck", "owner": "you",
                             "from_top": 1, "count": 1},
                  "to": "graveyard", "reason": "put",
                  "as": "dropped"},
                 {"op": "if",
                  "cond": {"exists": {
                      "ref": "dropped",
                      "filter": {"types": ["creature"],
                                 "race_has": "アウトレイジ",
                                 "evolution": False}}},
                  "then": [{"op": "move",
                            "select": {"ref": "dropped"},
                            "to": "bz", "reason": "put"}]}]}]},
        copy.deepcopy(STATIC_INF)]}

FORMS = {"dm23ex1-043": FORM_JACKY,
         "dmex16-007": FORM_MUGEN}
PROTO_OF = {"dm23ex1-043": "T1336",
            "dmex16-007": "T1337"}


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

def test_pilot488_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("faces", "name", "types", "civs", "cost",
                  "power", "races", "mana", "text",
                  "keywords", "abilities", "spell"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]
        if "faces" in form:
            fa = form["faces"][0]["abilities"]
            assert d.faces[0].abilities[-len(fa):] == fa
            assert d.faces[1].spell == form["faces"][1]["spell"]


def test_pilot488_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]
        if "faces" in form:
            fa = form["faces"][0]["abilities"]
            assert d.faces[0].abilities[-len(fa):] == fa
            assert d.faces[1].spell == form["faces"][1]["spell"]


def test_pilot488_invalid_forms():
    bad = copy.deepcopy(FORM_MUGEN)
    bad["abilities"][1]["affects"]["zone"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_JACKY)
    bad["faces"][1]["spell"][1]["cond"]["exists"]["bogus"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _opp_main_keys(rules, proto_id):
    """相手のメインステップの選択肢キーを返す。
    自分のターンは pass で送る。"""
    e = _build(rules,
               {"bz": [proto_id], "deck": ["T001"] * 10},
               {"hand": ["T006", "T001"],
                "mana": ["T005"] + ["T001"] * 9,
                "deck": ["T001"] * 10})
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d.get("player") == 1:
            return keys
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("opp main not reached")


def test_pilot488_mugen_blocks_opp_spells(rules):
    """無限皇型: 相手はマナ10枚あっても呪文
    T006 を唱えられない（コスト無限）。
    クリーチャー T001 は通常どおり召喚できる。"""
    keys = _opp_main_keys(rules, "T1337")
    assert "play:T006" not in keys
    assert "play:T001" in keys


def test_pilot488_jacky_blocks_opp_spells(rules):
    """ジャッキー型（ツインパクトのクリーチャー
    面）も同形に相手の呪文を封じる。"""
    keys = _opp_main_keys(rules, "T1336")
    assert "play:T006" not in keys
    assert "play:T001" in keys


def _drive(e, play=None, stop=None, limit=1200):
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
                and play in keys:
            e.answer([keys.index(play)])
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


def test_pilot488_jacky_spell_face_battle(rules):
    """ジャッキー呪文面型: 手札から呪文面を
    唱え、アウトレイジ T915 を出して相手の
    T001 とバトルさせる（両者パワー2000で
    相打ちになり、ともに墓地へ）。"""
    e = _build(rules,
               {"hand": ["T1336", "T915"],
                "mana": ["T005"] + ["T001"] * 5,
                "deck": ["T001"] * 10},
               {"bz": ["T001"], "deck": ["T001"] * 15})
    _drive(e, play="play:T1336:1",
           stop=lambda e: "T001" in _defns(e, "graveyard", 1))
    assert "T915" in _defns(e, "graveyard", 0)  # 出てバトルした
    assert "T915" not in _defns(e, "hand", 0)
    assert "T001" in _defns(e, "graveyard", 1)
    assert "T1336" in _defns(e, "graveyard", 0)
