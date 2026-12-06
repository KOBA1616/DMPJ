"""第739弾パイロット: knight_magic（イナバ・ギーゼ／ソウル・キャッチャー）。

実カード dm23ex2-109 爆獣イナバ・ギーゼ／魔弾ソウル・キャッチャー
（ツインパクト）の形:
- クリーチャー面「自分の他のナイトにスピードアタッカーを与える」は
  単体版 dmc58-016（同一カードの単体印刷）が登録済みの static。
- 呪文面「クリーチャーを1体、自分の墓地から手札に戻す。ナイト・マジック」は
  単体版 dmpcd02-b12 が登録済みで、ナイト・マジックは第738弾と同じ
  if＋may 再実行イディオム。

partial はクリーチャー面の素性だけで面構造が無かったため、2つの単体版を
典拠にツインパクトとして全面構築した。

T1721 イナバ型／ソウル・キャッチャー型で検証する:
(1) クリーチャー面が場にいると、自分の他のナイト（T799）に
    スピードアタッカーが付く（自分自身には付かない）。
(2) 場にナイトがいる状態で呪文面を唱える → 墓地のクリーチャー2体が
    （再実行でもう1体）手札に戻る。ナイトがいないと1体だけ（対照）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

_SPELL_FACE_BODY = [
    {"op": "move",
     "select": {"zone": "graveyard", "owner": "you",
                "filter": {"types": ["creature"]}, "count": 1},
     "to": "hand", "reason": "return"},
    {"op": "if",
     "cond": {"exists": {"zone": "bz", "owner": "you",
                         "filter": {"race_has": "ナイト"}}},
     "then": [{"op": "may", "body": [
         {"op": "move",
          "select": {"zone": "graveyard", "owner": "you",
                     "filter": {"types": ["creature"]}, "count": 1},
          "to": "hand", "reason": "return"}]}]},
]

FORM_DM23EX2_109 = {
    "id": "dm23ex2-109",
    "name": "爆獣イナバ・ギーゼ / 魔弾ソウル・キャッチャー",
    "faces": [
        {"name": "爆獣イナバ・ギーゼ",
         "types": ["creature"], "civs": ["fire"], "cost": 3, "power": 3000,
         "races": ["ドラゴノイド", "オリジン", "ナイト"],
         "abilities": [
             {"kind": "static",
              "affects": {"zone": "bz", "owner": "you", "other": True,
                          "filter": {"race_has": "ナイト"}},
              "mod": {"grant": ["speed_attacker"]}},
         ]},
        {"name": "魔弾ソウル・キャッチャー",
         "types": ["spell"], "civs": ["darkness"], "cost": 2,
         "spell": _SPELL_FACE_BODY},
    ],
    "mana": 1,
    "text": "爆獣イナバ・ギーゼ: 自分の他のナイトに「スピードアタッカー」を与える。（「スピードアタッカー」を持つクリーチャーは召喚酔いしない）／魔弾ソウル・キャッチャー: クリーチャーを１体、自分の墓地から手札に戻す。ナイト・マジック（バトルゾーンに自分のナイトがあれば、この呪文の能力をもう一度使ってもよい）",
    "source": {"official": "dm23ex2-109", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot739_parse():
    parse_card(copy.deepcopy(FORM_DM23EX2_109), TABLES)
    parse_card(find(PROTO, "T1721"), TABLES)


def test_pilot739_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DM23EX2_109)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot739_invalid_forms():
    bad = copy.deepcopy(FORM_DM23EX2_109)
    bad["faces"][0]["abilities"][0]["mod"]["grant"] = ["bogus_keyword"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DM23EX2_109)
    bad["faces"][1]["spell"][0]["to"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _cid(e, defn, p=0, zone=None):
    return next(i for i, c in enumerate(e.s.cards)
                if c.defn == defn and c.controller == p
                and (zone is None or c.zone == zone))


def test_pilot739_grant_speed_attacker_to_other_knights(rules):
    e = setup(rules, {"bz": ["T1721", "T799"]}, {})
    assert "speed_attacker" in e.chars(_cid(e, "T799"))["keywords"]
    assert "speed_attacker" not in e.chars(_cid(e, "T1721"))["keywords"]


def _cast_spell_face(e):
    s = e.s
    for _ in range(160):
        d = e.advance()
        if d is None or s.result is not None:
            return
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and "play:T1721:1" in keys:
            e.answer([keys.index("play:T1721:1")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_cards":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if s.active == 1:
            return


def _setup_spell(rules, with_knight):
    return scenario.build(rules, {
        "p0": {"hand": ["T1721"], "mana": ["T008"] * 4,
               "bz": ["T799"] if with_knight else [],
               "graveyard": ["T001", "T004"],
               "shield": ["T001"], "deck": ["T001"] * 8},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})


def _hand_defns(e, p=0):
    return sorted(e.s.cards[c].defn for c in e.s.zones["hand"][p])


def test_pilot739_soul_catcher_repeats_with_knight(rules):
    e = _setup_spell(rules, with_knight=True)
    _cast_spell_face(e)
    assert _hand_defns(e) == ["T001", "T004"]


def test_pilot739_soul_catcher_once_without_knight(rules):
    e = _setup_spell(rules, with_knight=False)
    _cast_spell_face(e)
    assert len(_hand_defns(e)) == 1
