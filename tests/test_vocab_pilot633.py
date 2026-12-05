"""第633弾 distinct_races（「異なる種族を持つクリーチャーを好きな数選ぶ」）の語彙パイロット。

T1558 種族選別型（自然・コスト3の呪文）:
- 山札の上から3枚を表向きにする（dm21-006 型の choose {from_top: 3, look: true, count: all} as: pile）
- その中からクリーチャーを好きな数選ぶ。ただし選んだカード同士は種族を共有してはいけない
  （distinct_races: true。distinct_costs／distinct_names と同じ積み上げ分岐に乗る。
  多重種族はすべて数える。1枚でも種族が重なれば選べない）
- 選んだカードを手札に加え、残りを好きな順序で山札の下に置く（move position: bottom＋order: choose）

試験用クリーチャー: T001（種族 テスト）、T005（種族 テスト＝T001 と同種族）、
T068（種族 ジョーカーズ・テスト）、T003 は呪文（選べない）。
山札の上3枚の並びは deck 引数の末尾が一番上になる（setup の仕様）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
PROTO = ROOT / "data" / "cards" / "proto.yaml"

TABLES = load_tables()

FORM_1558 = {
    "id": "T1558", "name": "種族選別型",
    "types": ["spell"], "civs": ["nature"],
    "cost": 3, "mana": 1,
    "text": "自分の山札の上から３枚を表向きにし、その中から異なる種族を持つクリーチャーを好きな数選ぶ。それらを手札に加え、残りを好きな順序で山札の下に置く。",
    "spell": [
        {"op": "choose",
         "select": {"zone": "deck", "owner": "you",
                    "from_top": 3, "look": True, "count": "all"},
         "as": "pile"},
        {"op": "move",
         "select": {"ref": "pile", "filter": {"types": ["creature"]},
                    "count": "any", "distinct_races": True, "look": True},
         "to": "hand", "reason": "return"},
        {"op": "move",
         "select": {"ref": "pile", "count": "all"},
         "to": "deck", "position": "bottom", "reason": "put",
         "order": "choose"},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot633_parse_and_skeleton():
    d = find(PROTO, "T1558")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1558
    parse_card(d, TABLES)


def test_pilot633_form_matches_json_schema():
    import copy
    import json
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    sel = schema["$defs"]["selector"]["properties"]
    assert sel["distinct_races"] == {"type": "boolean"}
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1558)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot633_invalid_forms():
    import copy
    bad = copy.deepcopy(FORM_1558)
    bad["spell"][1]["select"]["distinct_races"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1558)
    del bad["spell"][1]["select"]["count"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1558)
    bad["spell"][1]["select"]["count"] = "all"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _drive(e, picks, limit=600):
    """T1558 を唱え、山札の上3枚からの選択を picks（defn の列。
    空リストの段で止める）で進め、自分の2回目の charge 決定で止める。
    戻り値: 各 choose_cards 決定の option key 一覧（観測用）。"""
    charges = 0
    played = False
    seen = []
    pick_i = 0
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and d["player"] == 0:
            charges += 1
            if charges == 2:
                return seen
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif kind == "main" and d["player"] == 0 and not played \
                and "play:T1558" in keys:
            e.answer([keys.index("play:T1558")])
            played = True
        elif kind == "choose_cards":
            seen.append(list(keys))
            if pick_i < len(picks):
                want = picks[pick_i]
                pick_i += 1
                idx = next((i for i, k in enumerate(keys)
                            if k.startswith(f"deck:{want}:")), None)
                assert idx is not None, f"{want} が選択肢に無い: {keys}"
                e.answer([idx])
            else:
                e.answer([])
        elif kind == "order_cards":
            e.answer(list(range(len(keys))))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の2回目の charge に到達しなかった")


def _setup(rules, deck):
    return setup(rules,
                 {"hand": ["T1558"], "mana": ["T001"] * 3,
                  "shield": ["T001"] * 5, "deck": deck},
                 {"shield": ["T001"] * 5},
                 filler="T001", deck_size=20)


def test_pilot633_same_race_excluded(rules):
    """T001（テスト）を選んだ後、T005（テスト）は選択肢から消え、
    T068（ジョーカーズ・テスト）だけが残る。"""
    e = _setup(rules, ["T068", "T005", "T001"])
    seen = _drive(e, ["T001"])
    assert len(seen) >= 2
    second = seen[1]
    assert any(k.startswith("deck:T068:") for k in second)
    assert not any(k.startswith("deck:T005:") for k in second)
    assert not any(k.startswith("deck:T001:") for k in second)
    assert "T001" in _defns(e, "hand", 0)
    assert "T005" not in _defns(e, "hand", 0)
    # 残り T005・T068 は山札の下へ（順序は答えた通り＝T005 が上）
    assert _defns(e, "deck", 0)[-2:] == ["T005", "T068"]


def test_pilot633_two_distinct_races_both_picked(rules):
    """種族の異なる T001 と T068 は両方選べて手札へ。残り T005 は山札の下へ。"""
    e = _setup(rules, ["T005", "T068", "T001"])
    seen = _drive(e, ["T001", "T068"])
    assert len(seen) == 2
    assert "T001" in _defns(e, "hand", 0)
    assert "T068" in _defns(e, "hand", 0)
    assert _defns(e, "deck", 0)[-1] == "T005"


def test_pilot633_spell_not_selectable(rules):
    """上3枚に呪文 T003 が混ざっても選べない。T001 を選ぶと、
    残りの候補は T005（同種族で除外）と T003（呪文で対象外）だけに
    なるため 2回目の決定自体が出ず、T001 だけが手札へ。"""
    e = _setup(rules, ["T003", "T005", "T001"])
    seen = _drive(e, ["T001"])
    assert len(seen) == 1
    assert "T001" in _defns(e, "hand", 0)
    assert set(_defns(e, "deck", 0)[-2:]) == {"T003", "T005"}


def test_pilot633_pick_none(rules):
    """0枚選択もできる。3枚とも山札の下へ。"""
    e = _setup(rules, ["T068", "T005", "T001"])
    seen = _drive(e, [])
    assert len(seen) == 1
    assert set(_defns(e, "deck", 0)[-3:]) == {"T001", "T005", "T068"}
