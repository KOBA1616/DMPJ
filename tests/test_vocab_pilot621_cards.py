"""第621弾 replace_named_source_destroy_power_limit の実カードテスト。
dmx22b-074《ボルシャック・大和・ドラゴン》（正準）とツインパクト
dmbd16-001《ボルシャック・大和・ドラゴン / 大和ザンゲキ剣》の
登録形照合と実挙動。プロトテスト
（tests/test_vocab_pilot621.py）とは別 invocation
で実行すること。26-s002 は非正準の旧刷りで、正準
dmx22b-074 の aliases に畳み込まれる（別途登録しない）。
登録形は提出形と一致（source 以外）。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TABLES = load_tables()

TEXT_074 = ("スピードアタッカーＷ・ブレイカー攻撃中、自分の墓地にある火のカード１枚につきこのクリーチャーのパワーを+1000する。"
            "《ボルメテウス・武者・ドラゴン》の能力によって、相手のパワー6000以下のクリーチャーを１体破壊する時、かわりに相手のパワー12000以下のクリーチャーを１体破壊する。")

FORM_074 = {
    "id": "dmx22b-074", "name": "ボルシャック・大和・ドラゴン",
    "types": ["creature"], "civs": ["fire"],
    "cost": 6, "power": 6000, "races": ["アーマード・ドラゴン"],
    "mana": 1, "text": TEXT_074,
    "abilities": [
        {"kind": "static",
         "affects": "self",
         "mod": {"power_when": {
             "amount": 1000, "when": "attacking",
             "count": {"zone": "graveyard", "owner": "you",
                       "filter": {"civs": ["fire"]}}}}},
        {"kind": "replace",
         "when": {"event": "move", "from": "bz", "to": "graveyard",
                  "reason": "destroy",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"],
                                         "power_le": 6000}},
                  "cause": {"by": "you", "kind": "ability",
                            "name_has": "ボルメテウス・武者・ドラゴン"}},
         "instead": [
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "power_le": 12000},
                         "count": 1}}]},
    ],
    "keywords": ["speed_attacker", "double_breaker"],
}

TEXT_BD16 = ("ボルシャック・大和・ドラゴン: スピードアタッカー / Ｗ・ブレイカー / "
             "攻撃中、このクリーチャーのパワーを、自分の墓地にある火のカード１枚につき+1000する。 / "
             "《ボルメテウス・武者・ドラゴン》の能力によって、相手のパワー6000以下のクリーチャーを破壊する時、かわりに相手のパワー12000以下のクリーチャーを１体破壊する。 ／ "
             "大和ザンゲキ剣: S・トリガー / 相手のパワー4000以下のクリーチャーを１体破壊する。バトルゾーンに自分のドラゴンがあれば、かわりに相手のパワー12000以下のクリーチャーを１体破壊する。")

FORM_BD16 = {
    "id": "dmbd16-001",
    "faces": [
        {"name": "ボルシャック・大和・ドラゴン",
         "types": ["creature"], "civs": ["fire"],
         "cost": 6, "power": 6000,
         "races": ["アーマード・ドラゴン", "サムライ"],
         "keywords": ["speed_attacker", "double_breaker"],
         "abilities": FORM_074["abilities"]},
        {"name": "大和ザンゲキ剣",
         "types": ["spell"], "civs": ["fire"], "cost": 4,
         "keywords": ["s_trigger"],
         "spell": [
             {"op": "if",
              "cond": {"exists": {
                  "zone": "bz", "owner": "you",
                  "filter": {"race_has": "ドラゴン"}}},
              "then": [
                  {"op": "destroy",
                   "select": {"zone": "bz", "owner": "opp",
                              "filter": {"types": ["creature"],
                                         "power_le": 12000},
                              "count": 1}}],
              "else": [
                  {"op": "destroy",
                   "select": {"zone": "bz", "owner": "opp",
                              "filter": {"types": ["creature"],
                                         "power_le": 4000},
                              "count": 1}}]}]},
    ],
    "mana": 1,
    "text": TEXT_BD16,
}

BOLMETEUS = "dmex01-026"
YAMATO = "dmx22b-074"
TWINPACT = "dmbd16-001"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot621_cards_parse(rules):
    d = find(CONV, YAMATO)
    assert {k: v for k, v in d.items() if k != "source"} == FORM_074
    parse_card(d, TABLES)
    assert find(REAL_Y, YAMATO) is None
    # 26-s002 は別途登録されず、正準の aliases に畳み込まれる。
    assert find(CONV, "26-s002") is None
    assert "26-s002" in d["source"]["aliases"]
    t = find(CONV, TWINPACT)
    assert {k: v for k, v in t.items() if k != "source"} == FORM_BD16
    parse_card(t, TABLES)
    assert find(REAL_Y, TWINPACT) is None


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive(e, play_kind, play_key, picks, max_steps=500):
    """play_key で行動し、choose_cards は picks の defn 順に選ぶ。
    相手の charge 決定まで進める。"""
    played = False
    picks = list(picks)
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] == "charge" and d["player"] == 1:
            return
        if d["kind"] == play_kind and d["player"] == 0 \
                and not played and play_key in keys:
            e.answer([keys.index(play_key)])
            played = True
        elif d["kind"] == "pay_mana":
            e.answer(list(range(d.get("min", 1))))
        elif d["kind"] == "choose_cards" and picks:
            pick = picks.pop(0)
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == pick]
            assert idx, f"{pick} が候補に無い"
            e.answer(idx[:1])
        elif d["kind"] == "yes_no":
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("相手の charge 決定に到達しなかった")


def _attack_setup(rules, p0_bz, p1_bz, p0_extra=None, p1_extra=None):
    p0 = {"bz": p0_bz, "shield": ["T001"] * 5}
    p1 = {"bz": p1_bz, "shield": ["T001"] * 5}
    if p0_extra:
        p0.update(p0_extra)
    if p1_extra:
        p1.update(p1_extra)
    e = setup(rules, p0, p1, filler="T001", deck_size=20)
    for c in e.bz_tops(0):
        e.s.cards[c].entered_turn = -1
    return e


def test_pilot621_cards_replace_redirects_to_12000(rules):
    """実カードの大和でも、ボルメテウスの破壊は置換され、
    パワー9000の T1225 がかわりに破壊される。"""
    e = _attack_setup(rules, [YAMATO, BOLMETEUS], ["T001", "T1225"])
    _drive(e, "attack", f"attack:{BOLMETEUS}:player",
           ["T001", "T1225"])
    assert "T001" in _defns(e, "bz", 1)
    assert "T1225" in _defns(e, "graveyard", 1)
    assert "T001" not in _defns(e, "graveyard", 1)


def test_pilot621_cards_spell_face_no_dragon(rules):
    """呪文面「大和ザンゲキ剣」: 自分のドラゴンがいなければ
    パワー4000以下だけを破壊する（T001 が落ちる）。"""
    e = setup(rules,
              {"hand": [TWINPACT], "mana": ["T914"] * 4,
               "shield": ["T001"] * 5},
              {"bz": ["T001", "T1225"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, "main", f"play:{TWINPACT}:1", [])
    assert "T001" in _defns(e, "graveyard", 1)
    assert "T1225" in _defns(e, "bz", 1)


def test_pilot621_cards_spell_face_with_dragon(rules):
    """呪文面「大和ザンゲキ剣」: 自分のドラゴン（ボルメテウス）が
    いれば、かわりにパワー12000以下を破壊できる。"""
    e = setup(rules,
              {"bz": [BOLMETEUS], "hand": [TWINPACT],
               "mana": ["T914"] * 4, "shield": ["T001"] * 5},
              {"bz": ["T001", "T1225"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, "main", f"play:{TWINPACT}:1", ["T1225"])
    assert "T1225" in _defns(e, "graveyard", 1)
    assert "T001" in _defns(e, "bz", 1)
