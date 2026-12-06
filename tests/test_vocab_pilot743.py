"""第743弾パイロット: cost_sum_of_revealed（スピーカー）。

実カード dmex07-007 ロック“SPK”スピーカー（alias dmrp02-009）:
「このクリーチャーがバトルゾーンに出た時、自分の山札の上から３枚を
表向きにする。この３枚のコストの合計が６以下なら、その中の
クリーチャーをすべてタップしてバトルゾーンに出す。その後、残りを
好きな順序で山札の一番下に置く」

rejects では「公開した３枚のコスト合計を表す式が無い」とされていたが、
式 total_cost（対象カード群のコスト合計。バンドC1 U39 で既存）が
あるため新語彙なしで書ける:
- 山札の上から3枚は choose {from_top: 3, look: true, count: all} で
  pile に取る（第738弾グローリー・ゲートの先例）。
- 条件は if の cmp: [{total_cost: {ref: pile}}, "<=", 6]
  （converted 内に total_cost を cmp で使う先例あり）。
- 合計6以下なら pile のクリーチャーをすべてタップして出す
  （move to: bz, tapped: true）。
- 残りは move {to: deck, position: bottom, order: choose}。
  pile の ref は gen 照合されるため、出たクリーチャーは自動で
  「残り」から外れる。

T1726 スピーカー型で検証する:
(1) 上3枚が全てクリーチャーで合計6（T001×3）: 3体ともタップして出る。
(2) 合計が7以上（T004+T004+T001=8）: 何も出ず、3枚とも山札の下へ。
(3) 山札が2枚だけ（T001+T056、合計5）: クリーチャーだけタップして
    出て、呪文は山札の下（＝残り1枚）になる。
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
             "select": {"zone": "deck", "owner": "you", "from_top": 3,
                        "look": True, "count": "all"},
             "as": "pile"},
            {"op": "if",
             "cond": {"cmp": [{"total_cost": {"ref": "pile"}}, "<=", 6]},
             "then": [
                 {"op": "move",
                  "select": {"ref": "pile", "filter": {"types": ["creature"]},
                             "count": "all"},
                  "to": "bz", "reason": "put", "tapped": True}]},
            {"op": "move",
             "select": {"ref": "pile", "count": "all"},
             "to": "deck", "position": "bottom", "order": "choose",
             "reason": "put"}]}

FORM_DMEX07_007 = {
    "id": "dmex07-007",
    "name": "ロック“SPK”スピーカー",
    "types": ["creature"], "civs": ["fire"], "cost": 4, "power": 4000,
    "races": ["ビートジョッキー"],
    "abilities": [_CIP],
    "mana": 1,
    "text": "このクリーチャーがバトルゾーンに出た時、自分の山札の上から３枚を表向きにする。この３枚のコストの合計が６以下なら、その中のクリーチャーをすべてタップしてバトルゾーンに出す。その後、残りを好きな順序で山札の一番下に置く。",
    "source": {"official": "dmex07-007", "review": "pending",
               "aliases": ["dmrp02-009"]},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot743_parse():
    parse_card(copy.deepcopy(FORM_DMEX07_007), TABLES)
    parse_card(find(PROTO, "T1726"), TABLES)


def test_pilot743_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMEX07_007)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot743_invalid_forms():
    bad = copy.deepcopy(FORM_DMEX07_007)
    bad["abilities"][0]["effect"][0]["select"]["zone"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DMEX07_007)
    bad["abilities"][0]["effect"][2]["to"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _drive(e, play_key):
    s = e.s
    for _ in range(300):
        d = e.advance()
        if d is None or s.result is not None:
            return
        kind = d["kind"]
        opts = d["options"]
        keys = [o["key"] for o in opts]
        if kind == "main" and play_key in keys:
            e.answer([keys.index(play_key)])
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


def _bz(e, p=0):
    return [e.s.cards[c] for c in e.s.zones["bz"][0]
            if e.s.cards[c].owner == p]


def _deck(e, p=0):
    return [e.s.cards[c].defn for c in e.s.zones["deck"][p]]


def _play_speaker(rules, deck, deck_exact=False):
    spec = {"p0": {"hand": ["T1726"], "mana": ["T1726"] * 4,
                   "deck": deck, "shield": ["T001"]},
            "p1": {"shield": ["T001"] * 3, "deck": ["T001"] * 8},
            "seed": 5}
    if deck_exact:
        spec["deck_exact"] = [True, False]
        # filler が T001 だと、deck_exact の filler 除去で山札に置いた
        # T001 まで GR へ除かれてしまうため、filler を別カードにする
        spec["filler"] = "T004"
    e = scenario.build(rules, spec)
    _drive(e, "play:T1726")
    return e


def test_pilot743_all_creatures_enter_tapped(rules):
    e = _play_speaker(rules, ["T001", "T001", "T001"])
    bz = _bz(e)
    t001 = [c for c in bz if c.defn == "T001"]
    assert len(t001) == 3                      # 上3枚のクリーチャーが全部出た
    assert all(c.tapped for c in t001)         # タップして出る
    assert any(c.defn == "T1726" for c in bz)


def test_pilot743_sum_over_six_all_to_bottom(rules):
    e = _play_speaker(rules, ["T001", "T004", "T004"])
    bz = _bz(e)
    assert [c.defn for c in bz] == ["T1726"]   # 合計8では何も出ない
    deck = _deck(e)
    assert sorted(deck[-3:]) == ["T001", "T004", "T004"]  # 3枚とも山札の下へ


def test_pilot743_creature_enters_spell_to_bottom(rules):
    e = _play_speaker(rules, ["T001", "T056"], deck_exact=True)
    bz = _bz(e)
    t001 = [c for c in bz if c.defn == "T001"]
    assert len(t001) == 1 and t001[0].tapped   # 合計5: クリーチャーだけ出る
    assert _deck(e) == ["T056"]                # 呪文は残りとして山札の下へ
