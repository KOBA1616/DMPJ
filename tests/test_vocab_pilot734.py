"""第734弾パイロット: cross_free_while_linked（リンクしている時、無償でクロスできる）。

実カード dm28-035 白虎神テンセイ（自然コスト5、右G・リンク）の形:
「アクセル: このクリーチャーは、シールドをさらに1枚ブレイクする。
このクリーチャーがリンクしている時、このクリーチャーにクロスギアを
コストを支払わずにクロスしてもよい。」

新語彙なし（両ラベルとも既存の組合せ）:
- アクセルの追加ブレイクは static {accel: true, affects: self,
  mod: {breaks_add: 1}}（dmx21-013 と同型）。
- リンク中の無償クロスは static {affects: self,
  if: {cmp: [{link_count: self}, ">=", 2]}, mod: {allow: [{action: cross_free}]}}
  （dmex03-018 の allow [cross_free] と、リンク条件の link_count 形）。

T1716 テンセイ型で検証する:
(1) 左ゴッド（T203）とリンクすると cross_free の許可が立つ。リンクしないと立たない。
(2) ギアをクロスして攻撃するとシールドを2枚ブレイクする。クロスなしでは1枚。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_DM28_035 = {
    "id": "dm28-035",
    "name": "白虎神テンセイ",
    "types": ["creature"],
    "civs": ["nature"],
    "cost": 5,
    "power": 5000,
    "races": ["ゴッド", "サムライ"],
    "mana": 1,
    "keywords": ["right_g_link"],
    "abilities": [
        {"kind": "static", "accel": True, "affects": "self",
         "mod": {"breaks_add": 1}},
        {"kind": "static", "affects": "self",
         "if": {"cmp": [{"link_count": "self"}, ">=", 2]},
         "mod": {"allow": [{"action": "cross_free"}]}},
    ],
    "text": "アクセル（このクリーチャーにクロスギアがクロスされている時、このクリーチャーは次の能力を得る）。このクリーチャーは、シールドをさらに１枚ブレイクする。G・リンク《朱雀神ガリョウ》の右横。このクリーチャーがリンクしている時、このクリーチャーにクロスギアをコストを支払わずにクロスしてもよい。",
    "source": {"official": "dm28-035", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot734_parse():
    parse_card(copy.deepcopy(FORM_DM28_035), TABLES)
    parse_card(find(PROTO, "T1716"), TABLES)


def test_pilot734_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DM28_035)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot734_invalid_forms():
    bad = copy.deepcopy(FORM_DM28_035)
    bad["abilities"][0]["mod"]["breaks_add"] = "1"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DM28_035)
    bad["abilities"][1]["mod"]["allow"] = [{"action": "fly_free"}]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _keys(d):
    return [o["key"] for o in d["options"]]


def _cid(e, defn, p=0):
    return next(c for c in e.zlist("bz", p) if e.s.cards[c].defn == defn)


def _play_god(e, defn, link_prefix=None):
    entered = False
    for _ in range(60):
        d = e.advance()
        if d is None:
            return
        if any(e.s.cards[c].defn == defn for c in e.zlist("bz", 0)):
            entered = True
        keys = _keys(d)
        if d["kind"] == "choose_unlink":
            e.answer([keys.index("done")])
            continue
        if d["kind"] == "choose_link_target":
            if link_prefix:
                e.answer([next(i for i, k in enumerate(keys)
                               if k.startswith(link_prefix))])
            else:
                e.answer([keys.index("pass")])
            continue
        if entered:
            return
        if d["kind"] == "main" and f"play:{defn}" in keys:
            e.answer([keys.index(f"play:{defn}")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def test_pilot734_link_grants_cross_free(rules):
    e = setup(rules, {"bz": ["T203", "T656"], "hand": ["T1716"],
                      "mana": ["T001"] * 12}, {})
    _play_god(e, "T1716", link_prefix="bz:T203")
    t, g = _cid(e, "T1716"), _cid(e, "T656")
    assert e.s.cards[t].link != 0
    assert e.permits(g, "cross_free", t) or e.permits(t, "cross_free", g)


def test_pilot734_no_link_no_cross_free(rules):
    e = setup(rules, {"bz": ["T656"], "hand": ["T1716"],
                      "mana": ["T001"] * 12}, {})
    _play_god(e, "T1716")
    t, g = _cid(e, "T1716"), _cid(e, "T656")
    assert e.s.cards[t].link == 0
    assert not (e.permits(g, "cross_free", t) or e.permits(t, "cross_free", g))


def _attack_player(e):
    for _ in range(80):
        d = e.advance()
        if d is None:
            return
        keys = _keys(d)
        kind = d["kind"]
        if kind in ("charge", "main"):
            e.answer([keys.index("pass")])
        elif kind == "attack":
            if "attack:T1716:player" in keys:
                e.answer([keys.index("attack:T1716:player")])
            else:
                e.answer([keys.index("pass")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if e.s.active == 1:
            return


def test_pilot734_accel_breaks_two(rules):
    e = setup(rules, {"bz": ["T1716", "T656"]},
              {"shield": ["T001"] * 5})
    t = _cid(e, "T1716")
    e.s.cards[_cid(e, "T656")].crossed = list(e.s.ref(t))
    e.s.cards[t].entered_turn = -1
    before = len(e.zlist("shield", 1))
    _attack_player(e)
    assert before - len(e.zlist("shield", 1)) == 2


def test_pilot734_no_cross_breaks_one(rules):
    e = setup(rules, {"bz": ["T1716"]},
              {"shield": ["T001"] * 5})
    t = _cid(e, "T1716")
    e.s.cards[t].entered_turn = -1
    before = len(e.zlist("shield", 1))
    _attack_player(e)
    assert before - len(e.zlist("shield", 1)) == 1
