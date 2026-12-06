"""第738弾パイロット: knight_magic（ナイト・マジック。自分のナイトがあれば呪文をもう一度）。

実カード dmex17-074 魔光王機デ・バウラ伯／魔弾グローリー・ゲート
（ツインパクト）の呪文面の形:
「自分の山札の上から3枚を表向きにする。その中からナイトを1枚手札に加え、
残りを好きな順序で山札の下に置く。ナイト・マジック（バトルゾーンに自分の
ナイトがあれば、この呪文の能力をもう一度使ってもよい）」

新語彙なし: ナイト・マジックはキーワードではなく、呪文本体の後に
{if: {exists: 自分のナイト}, then: [may: 本体を再実行]} を置くイディオムとして
多数登録済み（単体版 dmpcd02-b02 魔弾グローリー・ゲートが同一テキストで
登録済み。本弾の呪文面はその形を面に写したもの）。

T1720 デ・バウラ型／グローリー・ゲート型で検証する:
(1) 場にナイト（T799）がいる状態で呪文面を唱える → 上3枚からナイトを
    手札に加え、ナイト・マジックでもう一度使って2枚目のナイトも加わる。
(2) 場にナイトがいない → 再実行は起きず1枚だけ（対照）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

_SPELL_BODY = [
    {"op": "choose",
     "select": {"zone": "deck", "owner": "you", "from_top": 3, "look": True,
                "count": "all"},
     "as": "pile"},
    {"op": "move",
     "select": {"ref": "pile", "filter": {"race_has": "ナイト"}, "count": 1},
     "to": "hand", "reason": "return"},
    {"op": "move",
     "select": {"ref": "pile", "count": "all"},
     "to": "deck", "reason": "return", "position": "bottom", "order": "choose"},
    {"op": "if",
     "cond": {"exists": {"zone": "bz", "owner": "you",
                         "filter": {"race_has": "ナイト"}}},
     "then": [{"op": "may", "body": [
         {"op": "choose",
          "select": {"zone": "deck", "owner": "you", "from_top": 3,
                     "look": True, "count": "all"},
          "as": "pile"},
         {"op": "move",
          "select": {"ref": "pile", "filter": {"race_has": "ナイト"},
                     "count": 1},
          "to": "hand", "reason": "return"},
         {"op": "move",
          "select": {"ref": "pile", "count": "all"},
          "to": "deck", "reason": "return", "position": "bottom",
          "order": "choose"},
     ]}]},
]

FORM_DMEX17_074 = {
    "id": "dmex17-074",
    "name": "魔光王機デ・バウラ伯 / 魔弾グローリー・ゲート",
    "faces": [
        {"name": "魔光王機デ・バウラ伯",
         "types": ["creature"], "civs": ["light"], "cost": 4, "power": 4000,
         "races": ["グレートメカオー", "ナイト"],
         "keywords": ["blocker", "cannot_attack_player"],
         "abilities": [
             {"kind": "trigger",
              "when": {"event": "move", "to": "bz", "subject": "self"},
              "effect": [{"op": "may", "body": [
                  {"op": "move",
                   "select": {"zone": "graveyard", "owner": "you",
                              "filter": {"types": ["spell"]}, "count": 1},
                   "to": "hand", "reason": "return"}]}]},
         ]},
        {"name": "魔弾グローリー・ゲート",
         "types": ["spell"], "civs": ["light"], "cost": 3,
         "spell": _SPELL_BODY},
    ],
    "mana": 1,
    "text": "魔光王機デ・バウラ伯: ブロッカー。このクリーチャーは、相手プレイヤーを攻撃できない。このクリーチャーが出た時、呪文を１枚、自分の墓地から手札に戻してもよい。／魔弾グローリー・ゲート: 自分の山札の上から３枚を表向きにする。その中からナイトを１枚手札に加え、残りを好きな順序で山札の下に置く。ナイト・マジック（バトルゾーンに自分のナイトがあれば、この呪文の能力をもう一度使ってもよい）",
    "source": {"official": "dmex17-074", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot738_parse():
    parse_card(copy.deepcopy(FORM_DMEX17_074), TABLES)
    parse_card(find(PROTO, "T1720"), TABLES)


def test_pilot738_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    import pathlib
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMEX17_074)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot738_invalid_forms():
    bad = copy.deepcopy(FORM_DMEX17_074)
    bad["faces"][1]["spell"][3]["cond"] = {"exists": {"zone": "moon", "owner": "you"}}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMEX17_074)
    bad["faces"][0]["keywords"] = ["blocker", "bogus_keyword"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _setup(rules, with_knight):
    e = scenario.build(rules, {
        "p0": {"hand": ["T1720"], "mana": ["T004"] * 6,
               "bz": ["T799"] if with_knight else [],
               "shield": ["T001"],
               "deck": ["T799", "T001", "T001", "T799", "T001", "T001"]},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})
    s = e.s
    deck = s.zones["deck"][0]
    knights = [c for c in deck if s.cards[c].defn == "T799"]
    others = [c for c in deck if s.cards[c].defn != "T799"]
    deck[:] = [knights[0], others[0], others[1], knights[1]] + others[2:] + knights[2:]
    return e


def _cast_spell_face(e):
    s = e.s
    for _ in range(160):
        d = e.advance()
        if d is None or s.result is not None:
            return
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and "play:T1720:1" in keys:
            e.answer([keys.index("play:T1720:1")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            idx = [j for j, o in enumerate(d["options"]) if "T799" in o["key"]]
            e.answer(idx[:1] if idx and d["min"] <= 1
                     else list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if s.active == 1:
            return


def _hand_defns(e, p=0):
    return sorted(e.s.cards[c].defn for c in e.s.zones["hand"][p])


def test_pilot738_knight_magic_repeats(rules):
    e = _setup(rules, with_knight=True)
    _cast_spell_face(e)
    assert _hand_defns(e) == ["T799", "T799"]


def test_pilot738_no_knight_no_repeat(rules):
    e = _setup(rules, with_knight=False)
    _cast_spell_face(e)
    assert _hand_defns(e) == ["T799"]
