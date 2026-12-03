"""語彙パイロット第515弾（cards 側）:
hand_trigger_free_cast（手札にある間の
誘発で自分自身を無料で使う、pure 2件
全件）— 対象:
- dm24ex3-058 ♪楽楽楽 楽楽楽楽 楽楽楽
  （proto T1386 型、alias dm24rp3-038 は
  独立 rejects 行なし）を登録
- dm24ex4-071 爆裂英雄 C・T・７
  （proto T1387 型、alias dm24ex4-pr031
  は独立 rejects 行なし）を登録

形は tests/test_vocab_pilot515.py 参照
（手札ゾーン誘発＋自己の無料使用。entered
への filter の追加が本弾の新規点）。

ラウンド549で登録（新規登録2件・差し戻し
0件・alias 畳み込み0件・stale 0件。
converted 10,552→10,554 / rejects
1,748→1,746）。hand_trigger_free_cast は
完全解消。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
_conv_cache を直接使う（第319弾以降の作法）。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_rules  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.test_vocab_pilot513 import _settle_to_main  # noqa: E402
from tests.test_vocab_pilot515 import (ABILITY_1386, ABILITY_1387,  # noqa: E402
                                       SPELL_1386, _drive, _in_zone)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
R = load_rules()
GAP = "hand_trigger_free_cast"
GAKU = "dm24ex3-058"
CT7 = "dm24ex4-071"

FORM_GAKU = {
    "id": GAKU, "name": "♪楽楽楽 楽楽楽楽 楽楽楽",
    "types": ["spell"], "civs": ["water"], "cost": 6, "mana": 1,
    "races": ["マジック・ソング"], "keywords": ["s_trigger"],
    "abilities": [ABILITY_1386], "spell": SPELL_1386,
    "text": ("S・トリガー（この呪文をシールドゾーンから手札に加える時、コストを支払わずにすぐ唱えてもよい）\n"
             "自分のコスト６以上のクリーチャーが召喚によって出た時、自分のマナゾーンに水文明があれば、この呪文を自分の手札から、コストを支払わずに唱えてもよい。\n"
             "相手のクリーチャーを１体選ぶ。相手はそれを山札の上か下に置く。"),
}

FORM_CT7 = {
    "id": CT7, "name": "爆裂英雄 C・T・７",
    "types": ["creature"], "civs": ["fire"], "cost": 7,
    "power": 7000, "races": ["マジック・フレイム・コマンド"],
    "mana": 1,
    "keywords": ["speed_attacker", "double_breaker"],
    "abilities": [ABILITY_1387],
    "text": ("スピードアタッカー（このクリーチャーは召喚酔いしない）\n"
             "W・ブレイカー（このクリーチャーはシールドを２つブレイクする）\n"
             "自分のクリーチャーが攻撃する時、このクリーチャーが自分の手札にあり、このターン自分がカードを７枚以上引いていて、このターン自分の《爆裂英雄 C・T・７》が出ていなければ、このクリーチャーを出してもよい。"),
}

FORMS = {GAKU: FORM_GAKU, CT7: FORM_CT7}
ALIASES = {GAKU: ["dm24rp3-038"], CT7: ["dm24ex4-pr031"]}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_family_fully_resolved():
    rows = _reject_rows()
    fam = [r["id"] for r in rows if (r.get("gaps") or []) == [GAP]]
    assert fam == []
    for cid, form in FORMS.items():
        a = find(CONVERTED, cid)
        assert a is not None, cid
        assert {k: v for k, v in a.items() if k != "source"} == form, cid
        assert not (a.get("source") or {}).get("unsupported")
        assert ((a.get("source") or {}).get("aliases") or []) \
            == ALIASES[cid], cid


def test_identity_not_stale():
    for cid, form in FORMS.items():
        assert canon_id(cid) == cid
        assert aliases_for(form["name"], cid) == ALIASES[cid]


def test_not_registered_anywhere_else():
    for cid in FORMS:
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), cid) is None, (cid, f)
        assert find(str(PROTO), cid) is None, cid


def test_text_matches_official():
    for prod, cid in (("24ex3", GAKU), ("24ex4", CT7)):
        rows = [json.loads(x) for x in
                (ROOT / f"data/cards/raw/by_product/{prod}.jsonl")
                .read_text(encoding="utf-8").splitlines() if x.strip()]
        off = next(r for r in rows if r["id"] == cid)
        assert FORMS[cid]["text"] == off["text"], cid
        assert FORMS[cid]["name"] == off["name"], cid


def test_gaku_casts_free_real():
    e = scenario.build(R, {
        "p0": {"hand": [GAKU, "T142"],
               "mana": ["T079"] + ["T001"] * 6,
               "shield": ["T001"]},
        "p1": {"bz": ["T001"], "shield": ["T001"],
               "deck": ["T005"] * 10},
        "seed": 41})
    target = e.zlist("bz", 1)[0]
    st = _drive(e, play="T142", yes_plan=(True, True),
                stop=lambda e: e.s.cards[target].zone == "hand")
    assert st.get("played") and st["yes_no"] == 2
    assert _in_zone(e, "graveyard", 0, GAKU)
    assert e.s.cards[target].zone == "hand"
    assert not _in_zone(e, "bz", 1, "T001")


def test_ct7_enters_real():
    e = scenario.build(R, {
        "p0": {"hand": [CT7], "bz": ["T005"],
               "mana": ["T001"] * 3, "shield": ["T001"]},
        "p1": {"shield": ["T001"]},
        "seed": 42})
    _settle_to_main(e)
    e.s.turn_counters["drew:0"] = 7
    st = _drive(e, attack="T005", yes_plan=(True,),
                stop=lambda e: _in_zone(e, "bz", 0, CT7))
    assert st.get("attacked") and st["yes_no"] == 1
    assert _in_zone(e, "bz", 0, CT7)
    assert not _in_zone(e, "hand", 0, CT7)
