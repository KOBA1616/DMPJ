"""第741弾パイロット: spell_replay（墓地から唱えて山札の下へ。ロマノフ）。

実カード dmx04-s02 暗黒GUY・ゼロ・ロマノフの攻撃時能力:
「コスト6以下の闇の呪文を1枚、自分の墓地からコストを支払わずに唱えてもよい。
その後、その呪文を自分の山札の一番下に置く」
の「唱えた後、山札の下に置く」を表す語彙が無いとして rejects に残っていた。
play_free には resolve_to / resolve_position が既にある（ops.py。
「唱えた後、墓地に置くかわりに山札の一番下に置く」は変換手順書の
既存イディオム）ため、新語彙なしで書ける。

CIP「自分の山札を見る。その中から闇のカードを1枚選び、自分の墓地に
置いてもよい。その後、山札をシャッフルする」は choose(look, count: all)
で山札全体を pile に取り、may の中で選んで置く形（ボルシャリオの先例）。

T1723 ロマノフ型で検証する:
(1) CIP: 山札の闇カード（T056）を選んで墓地に置ける。
(2) 攻撃時: 墓地の闇呪文（T056・コスト3）を無料で唱えて相手クリーチャーを
    破壊し、唱えた呪文は墓地ではなく山札の一番下に置かれる。
(3) 攻撃時の may を断ると呪文は墓地に残り、相手クリーチャーも残る（対照）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

_CIP = {"kind": "trigger",
        "when": {"event": "move", "to": "bz", "subject": "self"},
        "effect": [
            {"op": "choose",
             "select": {"zone": "deck", "owner": "you", "look": True, "count": "all"},
             "as": "pile"},
            {"op": "may", "body": [
                {"op": "choose",
                 "select": {"ref": "pile", "filter": {"civs": ["darkness"]}, "count": 1},
                 "as": "a"},
                {"op": "move", "select": {"ref": "a", "count": "all"},
                 "to": "graveyard", "reason": "put"}]},
            {"op": "shuffle"}]}
_ATK = {"kind": "trigger",
        "when": {"event": "attack", "subject": "self"},
        "effect": [
            {"op": "may", "body": [
                {"op": "play_free",
                 "select": {"zone": "graveyard", "owner": "you", "count": 1,
                            "filter": {"types": ["spell"], "civs": ["darkness"],
                                       "cost_le": 6}},
                 "resolve_to": "deck", "resolve_position": "bottom"}]}]}

FORM_DMX04_S02 = {
    "id": "dmx04-s02",
    "name": "暗黒GUY・ゼロ・ロマノフ",
    "types": ["creature"], "civs": ["darkness"], "cost": 7, "power": 8000,
    "races": ["ダークロード", "ドラゴン・ゾンビ", "ハンター"],
    "keywords": ["double_breaker"],
    "abilities": [_CIP, _ATK],
    "mana": 1,
    "text": "このクリーチャーをバトルゾーンに出した時、自分の山札を見る。その中から闇のカードを１枚選び、自分の墓地に置いてもよい。その後、山札をシャッフルする。\nこのクリーチャーが攻撃する時、コスト６以下の闇の呪文を１枚、自分の墓地からコストを支払わずに唱えてもよい。その後、その呪文を自分の山札の一番下に置く。\nW・ブレイカー",
    "source": {"official": "dmx04-s02", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot741_parse():
    parse_card(copy.deepcopy(FORM_DMX04_S02), TABLES)
    parse_card(find(PROTO, "T1723"), TABLES)


def test_pilot741_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMX04_S02)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot741_invalid_forms():
    bad = copy.deepcopy(FORM_DMX04_S02)
    bad["abilities"][1]["effect"][0]["body"][0]["resolve_to"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMX04_S02)
    bad["abilities"][1]["effect"][0]["body"][0]["resolve_position"] = "middle"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _drive(e, play_key=None, attack_key=None, may="yes", pick_defn=None):
    s = e.s
    for _ in range(300):
        d = e.advance()
        if d is None or s.result is not None:
            return
        kind = d["kind"]
        opts = d["options"]
        keys = [o["key"] for o in opts]
        if kind == "main" and play_key and play_key in keys:
            e.answer([keys.index(play_key)])
        elif kind == "attack" and attack_key and attack_key in keys:
            e.answer([keys.index(attack_key)])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index(may)])
        elif kind == "choose_cards":
            idx = None
            if pick_defn:
                for i, o in enumerate(opts):
                    if "cid" in o and e.s.cards[o["cid"]].defn == pick_defn:
                        idx = i
                        break
            e.answer([idx] if idx is not None else list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if s.active == 1:
            return


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.s.zones[zone][p]]


def _bz(e, p):
    # bz は共有ゾーン（state.py: 全クリーチャーが zones["bz"][0] に入り、
    # owner で区別する）。zones["bz"][1] は常に空なので使わない。
    return [e.s.cards[c].defn for c in e.s.zones["bz"][0]
            if e.s.cards[c].owner == p]


def test_pilot741_cip_put_darkness_card_to_graveyard(rules):
    e = scenario.build(rules, {
        "p0": {"hand": ["T1723"], "mana": ["T008"] * 7,
               "deck": ["T001", "T056", "T001", "T001", "T001"],
               "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})
    _drive(e, play_key="play:T1723", pick_defn="T056")
    assert "T056" in _defns(e, "graveyard")
    assert "T056" not in _defns(e, "deck")


def _setup_attack(rules):
    return scenario.build(rules, {
        "p0": {"bz": ["T1723"], "mana": ["T008"] * 3,
               "graveyard": ["T056"],
               "shield": ["T001"], "deck": ["T001"] * 8},
        "p1": {"bz": ["T001"],
               "shield": ["T001"] * 3, "deck": ["T001"] * 8},
        "seed": 5})


def test_pilot741_attack_recast_from_graveyard_to_deck_bottom(rules):
    e = _setup_attack(rules)
    _drive(e, attack_key="attack:T1723:player", pick_defn="T001")
    assert "T001" in _defns(e, "graveyard", p=1)      # T056 で破壊された
    assert "T056" not in _defns(e, "graveyard")       # 墓地には戻らない
    assert _defns(e, "deck")[-1] == "T056"            # 山札の一番下に置かれた


def test_pilot741_attack_decline_keeps_spell_in_graveyard(rules):
    e = _setup_attack(rules)
    # pick_defn は付けない: ブロック宣言の選択肢に T001 が混ざると
    # ドライバがブロックに回してしまい、バトルで落ちて対照にならない。
    _drive(e, attack_key="attack:T1723:player", may="no")
    assert "T056" in _defns(e, "graveyard")           # 唱えていないので墓地に残る
    assert "T001" in _bz(e, 1)                         # 相手クリーチャーも残る
