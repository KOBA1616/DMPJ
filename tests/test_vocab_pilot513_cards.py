"""語彙パイロット第513弾（cards 側）:
discard_replacement_summon（手札から捨てられる
時の置換で出す、pure 2件のうち1件）
— 対象:
- dm23sd1-004 翔竜提督ザークピッチ
  （proto T1384 型、alias 6件）を登録
- dm24ex3-rp1s08 グラディアン・バレット・
  ドラゴンは差し戻し（束単位の once 置換が
  未実装のため）

形は tests/test_vocab_pilot513.py 参照
（dm21-006/015 の確立形＋束の全件照合による
条件つきスピードアタッカー付与）。

ラウンド547で登録（新規登録1件・差し戻し
1件・alias 畳み込み0件・stale 0件。
converted 10,550→10,551 / rejects
1,750→1,749）。discard_replacement_summon
は残り1件。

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
from tests.test_vocab_pilot513 import (  # noqa: E402
    CIP, REPLACE, _answer_pending, _play, _run_ops, _stack_top)

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
R = load_rules()
GAP = "discard_replacement_summon"
ZARK = "dm23sd1-004"
GRADIAN = "dm24ex3-rp1s08"
ALIASES = {ZARK: ["dmc34-004", "dmc45-023", "dmc62-011", "dmc65-002",
                  "dmx09-003", "sp-025"]}

FORM = {
    "id": ZARK, "name": "翔竜提督ザークピッチ",
    "types": ["creature"], "civs": ["fire"], "cost": 8, "power": 6000,
    "races": ["アーマード・ドラゴン", "ファイアー・バード"], "mana": 1,
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": CIP},
        REPLACE,
    ],
    "text": ("W・ブレイカー（このクリーチャーはシールドを２つブレイクする）\n"
             "このクリーチャーが出た時、自分の山札の上から３枚を表向きにする。その中からアーマード・ドラゴンとファイアー・バードをすべて手札に加え、残りを好きな順序で山札の下に置く。表向きにしたカードがすべてドラゴンなら、このターン、このクリーチャーに「スピードアタッカー」を与える。（「スピードアタッカー」を持つクリーチャーは召喚酔いしない）\n"
             "相手のターン中に、このクリーチャーが自分の手札から捨てられる時、墓地に置くかわりに出しても良い。"),
}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_family_remaining_only_gradian():
    rows = _reject_rows()
    fam = [r["id"] for r in rows if (r.get("gaps") or []) == [GAP]]
    assert fam == [GRADIAN]
    a = find(CONVERTED, ZARK)
    assert a is not None
    assert {k: v for k, v in a.items() if k != "source"} == FORM
    assert not (a.get("source") or {}).get("unsupported")
    assert ((a.get("source") or {}).get("aliases") or []) == ALIASES[ZARK]


def test_identity_not_stale():
    assert canon_id(ZARK) == ZARK
    assert aliases_for(FORM["name"], ZARK) == ALIASES[ZARK]
    for al in ALIASES[ZARK]:
        assert canon_id(al) == ZARK


def test_not_registered_anywhere_else():
    for tid in (ZARK, *ALIASES[ZARK]):
        for f in ("data/cards/real.yaml",
                  "data/cards/real_akashic.yaml",
                  "data/cards/real_vocab.yaml",
                  "data/cards/real_zone.yaml"):
            assert find(str(ROOT / f), tid) is None, (f, tid)
        assert find(str(PROTO), tid) is None


def test_text_matches_official():
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product/23sd1.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    off = next(r for r in rows if r["id"] == ZARK)
    assert FORM["text"] == off["text"]


def test_cip_all_dragons_grants_speed_attacker_real():
    spec = {"p0": {"hand": [ZARK], "mana": ["T005"] * 8,
                   "bz": ["T005"], "graveyard": [ZARK] * 3},
            "p1": {"bz": ["T001"]}, "seed": 11}
    e = scenario.build(R, spec)
    top = list(e.s.zones["graveyard"][0])
    _stack_top(e, top)
    d = _play(e, f"play:{ZARK}")
    _answer_pending(e, d)
    me = next(c for c in e.s.zones["bz"][0] if e.cdef(c).id == ZARK)
    assert len(e.s.zones["hand"][0]) == 3
    assert "speed_attacker" in e.chars(me)["keywords"]


def test_discard_replacement_real():
    spec = {"p0": {"hand": [ZARK]},
            "p1": {"bz": ["T001"]}, "seed": 12}
    e = scenario.build(R, spec, first_player=1)
    card = e.s.zones["hand"][0][0]
    seen = _run_ops(e, [{"op": "move",
                         "select": {"zone": "hand", "owner": "opp",
                                    "count": 1},
                         "to": "graveyard", "reason": "discard"}],
                    you=1, yes_players=(0,))
    assert seen == [0]
    assert e.s.cards[card].zone == "bz"
    assert e.s.zones["graveyard"][0] == []
