"""語彙パイロット第516弾:
bazurenda_use_count（バズレンダの [OL]
能力の使用回数を条件式から参照する、
pure 2件のうち1件）— 式原子
bazurenda_uses の追加（defs / selectors /
schema）。

gap 名 bazurenda_use_count の2件は
「使用回数」の使い方が違う:

- コスパンダメソッド（dmrp13-s02）は
  「出た時、その{OL}能力を4回以上使った
  場合」に追加ターンを行うだけで、
  使用回数を条件式から読めれば解ける。
  使用回数は 1＋追加で支払った回数で、
  追加支払い回数はカード状態 c.bazurenda
  に残る（支払い時に記録され、移動
  イベントの適用で復元される）ため、
  式原子 {bazurenda_uses: self} を
  1＋c.bazurenda と定義する小拡張で足りる。
- マジックス（dmex19-s10）は差し戻し:
  「このクリーチャーの[OL]能力を使った時、
  それがこのターン中3回目なら」という
  [OL] 使用時の誘発そのものが未実装で
  （[OL] の複数回解決は pending 解決時に
  n 回分の子をまとめて積む形で、使用
  ごとの誘発窓が無い）、ターン内の
  [OL] 使用カウンタも無い。さらに効果は
  「コストの合計が6以下になるよう呪文を
  2枚まで選ぶ」という合計コスト制約つき
  選択で、これも別の未実装点。使用回数の
  参照だけでは解けないため本弾では扱わない。

対象: dmrp13-s02 コスパンダメソッド
（水 / コスト7 / パワー9000、proto
T1388 型、alias 無し）を登録し、
dmex19-s10 水の魔術師マジックス
（alias dmrp14-s02 は独立 rejects 行
なし）を差し戻す。対象とも real.yaml /
real_vocab.yaml / real_zone.yaml /
proto.yaml / converted.yaml のいずれにも
未登録（選定段階で実測）。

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

FORM = {
    "id": "T1388", "name": "コスパンダメソッド型",
    "types": ["creature"], "civs": ["water"], "cost": 7,
    "power": 9000, "races": ["トリックス", "チームウェイブ"],
    "mana": 1, "keywords": ["double_breaker"],
    "bazurenda": {"cost": 2, "civs": []},
    "abilities": [
        {"kind": "trigger", "bazurenda": True,
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "move",
                     "select": {"zone": "bz", "owner": "opp",
                                "filter": {"types": ["creature"]},
                                "count": 1},
                     "to": "hand", "reason": "return"}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "if": {"cmp": [{"bazurenda_uses": "self"}, ">=", 4]},
         "effect": [{"op": "extra_turn"}]}]}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


# ---------- parse / validation ----------

def test_pilot516_proto_parse(rules):
    c = proto_card("T1388")
    for k in ("name", "types", "civs", "cost", "power", "races",
              "mana", "keywords", "bazurenda", "abilities"):
        assert c[k] == FORM[k], ("T1388", k)
    d = rules.cards["T1388"]
    assert d.abilities[-len(FORM["abilities"]):] == FORM["abilities"]
    assert d.bazurenda == FORM["bazurenda"]


def test_pilot516_form_raw_parse():
    d = parse_card(copy.deepcopy(FORM), TABLES)
    assert d.abilities[-len(FORM["abilities"]):] == FORM["abilities"]


def test_pilot516_form_matches_json_schema():
    import json
    import pathlib
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot516_invalid_forms():
    bad = copy.deepcopy(FORM)
    bad["abilities"][1]["if"]["cmp"][0] = {"bazurenda_uses": "other"}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM)
    bad["abilities"][1]["if"]["cmp"][0] = {"bazurenda_uses_x": "self"}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _summon(rules, extra_pays):
    """T1388 をバズレンダ追加支払い extra_pays 回で
    召喚し、charge 決定が3回出るまで進める。
    state["charges"] に各ターンの active を
    記録する（追加ターンは実行と同時に
    extra_turns から消費されるため、余分
    ターンの有無はターンの並びで観測する）。"""
    e = scenario.build(rules, {
        "p0": {"hand": ["T1388"],
               # 追加支払いにも文明（水）が必要なので水マナを複数置く
               "mana": ["T079"] * 4 + ["T001"] * 12,
               "shield": ["T001"]},
        "p1": {"bz": ["T001"], "shield": ["T001"]},
        "seed": 51})
    state = {"yn": 0, "played": False, "charges": []}
    for _ in range(400):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            state["charges"].append(e.s.active)
            if len(state["charges"]) >= 3:
                break
        if kind == "main" and not state["played"] \
                and "play:T1388" in keys:
            e.answer([keys.index("play:T1388")])
            state["played"] = True
        elif kind == "yes_no":   # バズレンダの追加支払い
            state["yn"] += 1
            want = "yes" if state["yn"] <= extra_pays else "no"
            e.answer([keys.index(want)])
        elif kind == "pay_mana":
            # 本体支払いでは水マナ（T079）を1枚だけ使う組を
            # 選ぶ（全部使うと追加支払いの文明が枯れる）
            hit = [i for i, o in enumerate(d["options"])
                   if o["key"].count("T079") == 1]
            e.answer([hit[0] if hit else 0])
        elif kind == "choose_cards":
            hit = [i for i, o in enumerate(d["options"])
                   if e.s.cards[o["cid"]].defn == "T001"]
            e.answer(hit[:1] if hit else [0])
        elif kind == "order_pending":
            e.answer([0])   # 次に解決する誘発を1つ選ぶ
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return e, state


def test_pilot516_four_uses_grants_extra_turn(rules):
    """追加支払い3回＝使用4回で出すと、
    このターンの後に自分のターンがもう一度
    来る（charge の active 列が 0, 0, 1）。"""
    e, st = _summon(rules, 3)
    assert st["played"] and st["yn"] == 4   # yes×3 の後の確認まで
    assert any(e.s.cards[c].defn == "T1388"
               for c in e.zlist("bz", 0))
    # [OL] で相手のクリーチャーは手札に戻っている
    assert any(e.s.cards[c].defn == "T001"
               for c in e.zlist("hand", 1))
    assert st["charges"][:3] == [0, 0, 1]


def test_pilot516_three_uses_no_extra_turn(rules):
    """対照: 追加支払い2回＝使用3回では
    追加ターンは来ない（charge の active 列は
    0, 1, 0 の通常進行）。"""
    e, st = _summon(rules, 2)
    assert st["played"] and st["yn"] == 3
    assert any(e.s.cards[c].defn == "T1388"
               for c in e.zlist("bz", 0))
    assert st["charges"][:3] == [0, 1, 0]
