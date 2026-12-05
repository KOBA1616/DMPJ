"""第634弾 cost_may_per_count（「自分の墓地にある呪文１枚につき１少なくしてもよい」）の語彙パイロット。

T1559 フェルナンド型（闇・コスト11・パワー11000・デーモン・コマンド／ナイト・W・ブレイカー）:
- 召喚コスト軽減は static cost mod {amount: -1, count: {墓地の呪文}}＋cost_min: 1（第346弾・dm21-020 の確立形。
  同一クリーチャー面の旧刷り dmc68-002 と同型。opt_reduce（do＋per）ではない。「少なくしてもよい」の
  「てもよい」は cost mod 形では常時適用として扱うのが確立形の解釈）。
- 攻撃誘発は modify power {amount: -1000, count: {墓地の呪文}}。ただし count の owner は
  **対象カード基準**で評価されるため、相手クリーチャーを対象にする modify では owner: opp と書く
  （継続的効果の mod は _chars_calc で対象の env_self＝{you: 対象の持ち主} で数える。
  owner: you と書くと相手の墓地を数えて 0 になる。dmc68-002・dm26sd1-x005 の登録形はこの点で
  欠陥あり＝実測でパワーが下がらないことを確認済み。本弾では owner: opp で正しく動く形にする）。

試験用カード: T008（闇・コスト2のクリーチャー＝闇マナ役）、T003（水・コスト2の呪文＝墓地の呪文役）、
T001（パワー2000）／T005（パワー3000）＝攻撃誘発の対象役。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent

TABLES = load_tables()

FORM_1559 = {
    "id": "T1559", "name": "フェルナンド型",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 11, "power": 11000,
    "races": ["デーモン・コマンド", "ナイト"], "mana": 1,
    "keywords": ["double_breaker"],
    "text": ("このクリーチャーの召喚コストを、自分の墓地にある呪文１枚につき１少なくしてもよい。ただし、コストは０以下にはならない。\n"
             "このクリーチャーが攻撃する時、相手のクリーチャーを１体選ぶ。このターン、そのクリーチャーのパワーは、自分の墓地にある呪文１枚につき －1000される。\n"
             "W・ブレイカー"),
    "abilities": [
        {"kind": "static", "affects": "self", "zone": "hand",
         "mod": {"cost": {"amount": -1,
                          "count": {"zone": "graveyard", "owner": "you",
                                    "filter": {"types": ["spell"]}}},
                 "cost_min": 1}},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "modify",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]}, "count": 1},
              # count の owner は対象基準のため opp（＝効果の使用者の墓地）
              "mod": {"power": {"amount": -1000,
                                "count": {"zone": "graveyard", "owner": "opp",
                                          "filter": {"types": ["spell"]}}}},
              "duration": "end_of_turn"}]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot634_parse_and_skeleton():
    d = find(PROTO, "T1559")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1559
    parse_card(d, TABLES)


def test_pilot634_form_matches_json_schema():
    import copy
    import json
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1559)))
    assert not errs, [str(e)[:200] for e in errs]


def _defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _tapped_mana(e, player=0):
    return [c for c in e.zlist("mana", player) if e.s.cards[c].tapped]


def _setup_summon(rules, grave, mana_n):
    return setup(rules,
                 {"hand": ["T1559"], "mana": ["T008"] * mana_n,
                  "graveyard": grave,
                  "shield": ["T001"] * 5, "deck": ["T001"] * 10},
                 {"shield": ["T001"] * 5},
                 filler="T001", deck_size=20)


def _drive_summon(e, limit=600):
    """T1559 を唱えて支払い、バトルゾーンに出たのを確認したら止める。
    （唱えた後は手札が空のため main 決定は省略され、そのまま相手ターンへ
    進む。2回目の charge まで進めるとアンタップでタップ数が見えなくなる）"""
    played = False
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        if e.s.result is not None:
            break
        if played and "T1559" in _defns(e, "bz", 0):
            return
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d["player"] == 0 and not played \
                and "play:T1559" in keys:
            e.answer([keys.index("play:T1559")])
            played = True
        elif kind == "pay_mana":
            assert len(keys) == 1, f"pay_mana の選択肢が1つでない: {keys}"
            e.answer([0])
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("召喚を確認できなかった")


def test_pilot634_pay_cost_counts_graveyard_spells(rules):
    """pay_cost: 呪文0枚→11、2枚→9、12枚→1（cost_min: 1）。"""
    for n, want in ((0, 11), (2, 9), (12, 1)):
        e = _setup_summon(rules, ["T003"] * n, 11)
        cid = next(c for c in e.zlist("hand", 0)
                   if e.s.cards[c].defn == "T1559")
        assert e.chars_ro(cid)["pay_cost"] == want
        assert e.chars_ro(cid)["cost"] == 11


def test_pilot634_summon_with_two_spells(rules):
    """墓地の呪文2枚で 11→9。9マナタップで召喚できる。"""
    e = _setup_summon(rules, ["T003", "T003"], 9)
    _drive_summon(e)
    assert "T1559" in _defns(e, "bz", 0)
    assert len(_tapped_mana(e)) == 9


def test_pilot634_summon_floor_one(rules):
    """墓地の呪文12枚でも 11→1（cost_min: 1）。1マナタップで召喚。"""
    e = _setup_summon(rules, ["T003"] * 12, 1)
    _drive_summon(e)
    assert "T1559" in _defns(e, "bz", 0)
    assert len(_tapped_mana(e)) == 1


def _setup_attack(rules, opp_bz):
    return setup(rules,
                 {"bz": ["T1559"], "graveyard": ["T003", "T003"],
                  "mana": ["T008"] * 3,
                  "shield": ["T001"] * 5, "deck": ["T001"] * 10},
                 {"bz": opp_bz, "shield": ["T001"] * 5},
                 filler="T001", deck_size=20)


def test_pilot634_attack_trigger_single_target_auto_applies(rules):
    """相手クリーチャー1体なら誘発の選択は決定なしで自動適用される。
    パワー 2000→0 になった T001 は SBA で破壊され、choose_shields
    時点で墓地にいる（パワーを bz で読むと墓地送り後の印刷値に戻るため、
    墓地行きで判定する。owner: you 形の dmc68-002 では T001 は bz に残る）。"""
    e = _setup_attack(rules, ["T001"])
    for _ in range(30):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d["player"] == 0 \
                and "attack:T1559:player" in keys:
            e.answer([keys.index("attack:T1559:player")])
        elif kind == "choose_shields":
            assert "T001" not in _defns(e, "bz", 1)
            assert "T001" in _defns(e, "graveyard", 1)
            return
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("choose_shields に到達しなかった")


def test_pilot634_attack_trigger_two_targets_choose_one(rules):
    """相手クリーチャー2体なら誘発の選択が出る。T001 を選ぶと
    T001 だけ墓地へ（パワー0で破壊）。T005 は bz に残り 3000 のまま。"""
    e = _setup_attack(rules, ["T001", "T005"])
    opp5 = next(c for c in e.zlist("bz", 1)
                if e.s.cards[c].defn == "T005")
    for _ in range(30):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d["player"] == 0 \
                and "attack:T1559:player" in keys:
            e.answer([keys.index("attack:T1559:player")])
        elif kind == "choose_cards":
            idx = next(i for i, k in enumerate(keys)
                       if k.startswith("bz:T001:"))
            e.answer([idx])
        elif kind == "choose_shields":
            assert "T001" not in _defns(e, "bz", 1)
            assert "T001" in _defns(e, "graveyard", 1)
            assert "T005" in _defns(e, "bz", 1)
            assert e.chars_ro(opp5)["power"] == 3000
            return
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("choose_shields に到達しなかった")
