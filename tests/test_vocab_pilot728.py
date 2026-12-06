"""第728弾パイロット: ignore_abilities（あたりポンの助）。

実カード dmex03-s01 あたりポンの助（ゼロ文明コスト6、W・ブレイカー）の形:
「このクリーチャーがバトルゾーンに出た時、《あたりポンの助》以外のクリーチャーの
カード名を1つ選ぶ。選んだ名前を持つクリーチャーの能力をすべて無視する。」

- choose_name へ exclude 引数を追加した（choose_race の exclude と同形、
  dmsim/base/opvocab.py の宣言と一致）。自分の名前は選択肢に出ない。
- 選んだ名前は declares に入り、static {affects: {zone: bz, owner: any,
  filter: {types: [creature], name: {declared: pon}}}, mod: {ignore: [all]}} が
  その名前を持つ両プレイヤーのクリーチャーの能力を無視する（常在型の発生源は
  chars/permits の無視判定がそのまま拾う。第722弾の ignore と同じ機構）。
- ポンが場を離れれば発生源の static が消えるので無視も終わる。

T1712 あたりポン型で検証する:
(1) 選択肢から自分の名前が外れ、宣言が declares に入る。
(2) 名前を持つクリーチャー（両プレイヤー）のブロッカーが無視される。
(3) 別の名前を選ぶと対象のクリーチャーは無視されない（対照）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

FORM_DMEX03_S01 = {
    "id": "dmex03-s01",
    "name": "あたりポンの助",
    "types": ["creature"],
    "civs": ["zero"],
    "cost": 6,
    "power": 6000,
    "races": ["ジョーカーズ"],
    "mana": 1,
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose_name", "as": "pon", "exclude": "あたりポンの助"},
         ]},
        {"kind": "static",
         "affects": {"zone": "bz", "owner": "any",
                     "filter": {"types": ["creature"],
                                "name": {"declared": "pon"}}},
         "mod": {"ignore": ["all"]}},
    ],
    "text": "W・ブレイカー。このクリーチャーがバトルゾーンに出た時、《あたりポンの助》以外のクリーチャーのカード名を１つ選ぶ。選んだ名前を持つクリーチャーの能力をすべて無視する。",
    "source": {"official": "dmex03-s01", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot728_parse():
    parse_card(copy.deepcopy(FORM_DMEX03_S01), TABLES)
    parse_card(find(PROTO, "T1712"), TABLES)


def test_pilot728_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMEX03_S01)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot728_invalid_forms():
    bad = copy.deepcopy(FORM_DMEX03_S01)
    bad["abilities"][1]["mod"]["ignore"] = ["bogus"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMEX03_S01)
    del bad["abilities"][0]["effect"][0]["as"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMEX03_S01)
    bad["abilities"][0]["effect"][0]["bogus_arg"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _cid(e, defn, p):
    return next(i for i, c in enumerate(e.s.cards)
                if c.defn == defn and c.controller == p)


def _play_pon_and_name(e, name_sub):
    """T1712 をプレイし、choose_name で name_sub を含む名前を選ぶ。
    (選択肢のキー列, 宣言後の declares) を返す。"""
    seen = None
    played = False
    for _ in range(500):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "choose_name":
            seen = list(keys)
            idx = [i for i, k in enumerate(keys) if name_sub in k]
            e.answer(idx[:1] if idx else [0])
            for _ in range(30):
                if e.s.declares:
                    break
                d2 = e.advance()
                if d2 is None:
                    break
                k2 = [o["key"] for o in d2["options"]]
                if "pass" in k2:
                    e.answer([k2.index("pass")])
                else:
                    e.answer(list(range(d2.get("min", 0))))
            break
        if kind == "main" and "play:T1712" in keys and not played:
            e.answer([keys.index("play:T1712")])
            played = True
        elif kind == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return seen


def _setup(rules):
    return scenario.build(rules, {
        "p0": {"hand": ["T1712"], "mana": ["T1712"] + ["T001"] * 7,
               "bz": ["T004"], "shield": ["T001"], "deck": ["T001"] * 10},
        "p1": {"bz": ["T004"], "shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 11})


def test_pilot728_exclude_and_ignore_both_sides(rules):
    e = _setup(rules)
    t4_own, t4_opp = _cid(e, "T004", 0), _cid(e, "T004", 1)
    assert e.permits(t4_own, "block") is True
    assert e.permits(t4_opp, "block") is True
    seen = _play_pon_and_name(e, "迎撃の盾兵")
    assert seen is not None
    assert not any("あたりポン型" in k for k in seen)  # 自分の名前は選べない
    assert any("迎撃の盾兵" in k for k in seen)
    assert e.s.declares.get("pon") == "迎撃の盾兵"
    assert e.permits(t4_own, "block") is False  # 自分の獣も
    assert e.permits(t4_opp, "block") is False  # 相手の獣も無視される


def test_pilot728_other_name_leaves_target(rules):
    e = _setup(rules)
    t4_own = _cid(e, "T004", 0)
    _play_pon_and_name(e, "試験用ダミー")
    assert e.s.declares.get("pon") == "試験用ダミー"
    assert e.permits(t4_own, "block") is True
