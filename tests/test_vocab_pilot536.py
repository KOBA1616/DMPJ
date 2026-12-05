"""語彙パイロット第536弾: w_mekurade（W・メクレイド、pure 2件）。

対象家族 w_mekurade は2枚とも「W・メクレイド」（山札の上から6枚を
見て、指定種族・指定コスト以下のカードを2枚まで実行）を持ち、既存の
op mekurade（通常メクレイド＝3枚見て1枚まで）では2枚目が表せなかった。

- 本弾で op mekurade に引数 count（実行できる枚数の上限、既定1）を
  追加する（ops.py の @op 宣言＋実装／ base/opvocab.py ／
  card.schema.json 再生成）。picks を os に持つ while ループで
  1枚ずつ諮問し、選ばれた順に実行する（shield_plus と同じ作法）。
- 刃鬼型: 「召喚によって出た時」は when reason: summon（第282弾）、
  攻撃時と2つの誘発に分解。どちらも mekurade {look: 6, count: 2}。
- シス型: 攻撃誘発＋may の中に mekurade {look: 6, count: 2}。

proto:
- T1426（刃鬼型、dm26sd1-l001）
- T1427（シス型、dm26sd1-m003f）
"""
import copy
import json
from pathlib import Path

import pytest

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()

_MEK_HUNTER = {"op": "mekurade",
               "filter": {"types": ["creature"], "race_has": "ハンター"},
               "cost_le": 10, "look": 6, "count": 2}

FORM_1426 = {
    "id": "T1426", "name": "刃鬼型",
    "types": ["creature"], "civs": ["water", "fire", "nature"],
    "cost": 11, "power": 17000,
    "races": ["レッド・コマンド・ドラゴン", "ジャイアント・ハンター",
              "ゼニス"],
    "mana": 1,
    "keywords": ["triple_breaker"],
    "abilities": [
        {"kind": "static", "zone": "hand", "affects": "self",
         "mod": {"cost": {"amount": -1,
                          "count": {"zone": "bz", "owner": "you",
                                    "filter": {"types": ["creature"],
                                               "race_has": "ハンター"}}}}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"deny": ["be_chosen", "be_attacked"]},
              "duration": "until_next_own_turn_start"}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self",
                  "reason": "summon"},
         "effect": [_MEK_HUNTER]},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [_MEK_HUNTER]},
        {"kind": "static", "affects": "self",
         "if": {"cmp": [{"count": {"zone": "shield", "owner": "opp"}},
                        ">=", 5]},
         "mod": {"grant": ["speed_attacker"]}},
    ],
    "text": ("シンパシー：自分のハンター・クリーチャー（このカードの"
             "実行コストを、自分のハンター・クリーチャー１体につき"
             "１少なくする。ただしコストは０以下にならない）\n"
             "ジャストダイバー\n"
             "T・ブレイカー （このクリーチャーはシールドを３つブレイクする）\n"
             "このクリーチャーが召喚によって出た時または攻撃する時、"
             "ハンター・W・メクレイド10する。（自分の山札の上から６枚を"
             "見る。その中から指定の種族で指定のコスト以下のクリーチャー"
             "を２体まで、コストを支払わずに召喚してもよい。残りを"
             "好きな順序で山札の下に置く）\n"
             "相手のシールドが５つ以上あれば、このクリーチャーに"
             "「スピードアタッカー」を与える。"),
}

FORM_1427 = {
    "id": "T1427", "name": "シス型",
    "types": ["creature"], "civs": ["darkness"], "cost": 6,
    "power": 9000, "races": ["アビスキマイラ"], "mana": 1,
    "keywords": ["abyss_rush", "double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify",
              "select": {"zone": "bz", "owner": "opp", "count": 1},
              "mod": {"power": -999999}, "duration": "end_of_turn"}]},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "may", "body": [
                 {"op": "mekurade",
                  "filter": {"types": ["creature"], "race_has": "アビス"},
                  "cost_le": 5, "look": 6, "count": 2}]}]},
    ],
    "text": ("アビスラッシュ（このクリーチャーを自分の墓地から召喚して"
             "もよい。そうしたら、このターン、このクリーチャーは"
             "プレイヤーを攻撃でき、このターンの終わりに山札の下に"
             "置かれる）\n"
             "W・ブレイカー（このクリーチャーはシールドを２つブレイクする）\n"
             "このクリーチャーが出た時、相手のクリーチャーを１体選ぶ。"
             "このターン、そのクリーチャーのパワーを －∞ する。"
             "（パワー０以下のクリーチャーは破壊される）\n"
             "このクリーチャーが攻撃する時、アビス・W・メクレイド５して"
             "もよい。（自分の山札の上から６枚を見る。その中から指定の"
             "種族で指定のコスト以下のクリーチャーを２体まで、コストを"
             "支払わずに召喚してもよい。残りを好きな順序で山札の下に置く）"),
}


def test_parse_and_skeleton_1426():
    d = find(PROTO, "T1426")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1426


def test_parse_and_skeleton_1427():
    d = find(PROTO, "T1427")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1427


def test_pilot536_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1426, FORM_1427):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot536_invalid_forms():
    bad = copy.deepcopy(FORM_1427)
    bad["abilities"][1]["effect"][0]["body"][0]["count"] = "2"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1427)
    bad["abilities"][1]["effect"][0]["body"][0]["look"] = "6"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _fix_deck_top(e, p, wants):
    deck = e.s.zones["deck"][p]
    for i, want in enumerate(wants):
        c = next(c for c in deck if e.s.cards[c].defn == want)
        deck.remove(c)
        deck.insert(i, c)


def _drive_mekurade(e, attacker_key, picks, may=True):
    """攻撃→（may はい）→ picks の順に choose_cards で選ぶ共通ドライバ。"""
    picks = list(picks)
    for _ in range(400):
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack":
            e.answer([keys.index(attacker_key)]
                     if attacker_key in keys else [keys.index("pass")])
        elif d["kind"] == "yes_no":
            want = "yes" if may else "no"
            e.answer([keys.index(want)] if want in keys else [0])
        elif d["kind"] == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if picks
                        and e.s.cards[o["cid"]].defn == picks[0]), None)
            if hit is not None:
                picks.pop(0)
                e.answer([hit])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if not picks:
            return


def test_sis_w_mekurade_plays_two(rules):
    """T1427: 攻撃時、上6枚からアビス2枚を両方とも実行する。
    非アビスは場に出ない。"""
    e = setup(rules, {"bz": ["T1427"], "deck": ["T858", "T860", "T859"]},
              {"bz": [], "shield": ["T001"] * 3})
    _fix_deck_top(e, 0, ["T858", "T860", "T859", "T001", "T001", "T001"])
    _drive_mekurade(e, "attack:T1427:player", ["T858", "T860"])
    for _ in range(30):
        if "T860" in _defns(e, "bz", 0):
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        e.answer([keys.index("pass")] if "pass" in keys
                 else list(range(d.get("min", 0))))
    assert "T858" in _defns(e, "bz", 0)
    assert "T860" in _defns(e, "bz", 0)
    assert "T859" not in _defns(e, "bz", 0)
    assert "T859" in _defns(e, "deck", 0)     # 残りは山札（下）へ


def test_sis_w_mekurade_may_decline_second(rules):
    """2枚目は断れる: 1枚だけ実行し、もう1枚は山札に残る。"""
    e = setup(rules, {"bz": ["T1427"], "deck": ["T858", "T860"]},
              {"bz": [], "shield": ["T001"] * 3})
    _fix_deck_top(e, 0, ["T858", "T860", "T001", "T001", "T001", "T001"])
    picked = {"done": False}
    for _ in range(300):
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack":
            e.answer([keys.index("attack:T1427:player")]
                     if "attack:T1427:player" in keys
                     else [keys.index("pass")])
        elif d["kind"] == "yes_no":
            e.answer([keys.index("yes")] if "yes" in keys else [0])
        elif d["kind"] == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if not picked["done"]
                        and e.s.cards[o["cid"]].defn == "T858"), None)
            if hit is not None:
                picked["done"] = True
                e.answer([hit])
            else:
                e.answer([])          # 2枚目は断る
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if picked["done"] and "T858" in _defns(e, "bz", 0) \
                and "T860" in _defns(e, "deck", 0):
            break
    assert "T858" in _defns(e, "bz", 0)
    assert "T860" in _defns(e, "deck", 0)


def test_jinki_summon_w_mekurade_plays_two_hunters(rules):
    """T1426: 召喚によって出た時の誘発で、ハンター2枚が場に出て、
    見た残りは山札の下へ行く。"""
    e = setup(rules,
              {"hand": ["T1426"],
               "mana": ["T003", "T551"] + ["T001"] * 9,
               "deck": ["T1246", "T1248"]},
              {"bz": [], "shield": ["T001"] * 3})
    _fix_deck_top(e, 0, ["T1246", "T1248", "T001", "T001", "T001", "T001"])
    picks = ["T1246", "T1248"]
    for _ in range(400):
        if "T1246" in _defns(e, "bz", 0) and "T1248" in _defns(e, "bz", 0):
            break
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and "play:T1426" in keys:
            e.answer([keys.index("play:T1426")])
        elif d["kind"] == "pay_mana":
            e.answer(list(range(len(keys))))
        elif d["kind"] == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if picks
                        and e.s.cards[o["cid"]].defn == picks[0]), None)
            if hit is not None:
                picks.pop(0)
                e.answer([hit])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "T1426" in _defns(e, "bz", 0)
    assert "T1246" in _defns(e, "bz", 0)
    assert "T1248" in _defns(e, "bz", 0)
