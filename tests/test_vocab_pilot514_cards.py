"""語彙パイロット第514弾（cards 側）:
hand_shield_recycle（手札とシールドの
入れ替え、pure 2件のうち1件）
— 対象:
- dm33-011 サイキック・ユー（proto T1385 型、
  alias 無し）を登録
- dm26sd1-f004 Vチャロンは差し戻し
  （並び順の決定者が選ばれたプレイヤー自身で
  あるべきところ、move の order: choose は
  効果の使用者にしか諮問できないため）

形は tests/test_vocab_pilot514.py 参照
（トリック・クラッカーの may＋exists の型）。

ラウンド548で登録（新規登録1件・差し戻し
1件・alias 畳み込み0件・stale 0件。
converted 10,551→10,552 / rejects
1,749→1,748）。hand_shield_recycle は残り1件。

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
from tests.test_vocab_pilot514 import SPELL, _resolve  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
R = load_rules()
GAP = "hand_shield_recycle"
PSY = "dm33-011"
VCHA = "dm26sd1-f004"

FORM = {
    "id": PSY, "name": "サイキック・ユー",
    "types": ["spell"], "civs": ["water"], "cost": 5, "mana": 1,
    "keywords": ["s_trigger"], "spell": SPELL,
    "text": ("S・トリガー\n"
             "自分の手札を１枚、裏向きにして、新しいシールドとしてシールドゾーンに加えてもよい。そうした場合、自分のシールドを１枚、手札に加える。ただし、そのシールドの「S・トリガー」能力は使えない。\n"
             "相手の手札を見て、その中から１枚選ぶ。そのカードを裏向きにし、新しいシールドとして持ち主のシールドゾーンに加えてもよい。そうした場合、相手のシールドを１枚選び、相手はそれを自身の手札に加える。ただし、そのシールドの「S・トリガー」能力は使えない。"),
}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_family_remaining_only_vcharon():
    rows = _reject_rows()
    fam = [r["id"] for r in rows if (r.get("gaps") or []) == [GAP]]
    assert fam == [VCHA]
    a = find(CONVERTED, PSY)
    assert a is not None
    assert {k: v for k, v in a.items() if k != "source"} == FORM
    assert not (a.get("source") or {}).get("unsupported")
    assert ((a.get("source") or {}).get("aliases") or []) == []


def test_identity_not_stale():
    assert canon_id(PSY) == PSY
    assert aliases_for(FORM["name"], PSY) == []


def test_not_registered_anywhere_else():
    for f in ("data/cards/real.yaml",
              "data/cards/real_akashic.yaml",
              "data/cards/real_vocab.yaml",
              "data/cards/real_zone.yaml"):
        assert find(str(ROOT / f), PSY) is None, f
    assert find(str(PROTO), PSY) is None


def test_text_matches_official():
    rows = [json.loads(x) for x in
            (ROOT / "data/cards/raw/by_product/33.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]
    off = next(r for r in rows if r["id"] == PSY)
    assert FORM["text"] == off["text"]


def test_recycle_both_sides_real():
    spec = {"p0": {"hand": [PSY, "T079"], "mana": ["T079"] * 5,
                   "shield": ["T001"], "bz": ["T079"]},
            "p1": {"hand": ["T005"], "shield": ["T025"], "bz": ["T001"]},
            "seed": 21}
    e = scenario.build(R, spec)
    d = _settle_to_main(e)
    keys = [o["key"] for o in d["options"]]
    key = next(k for k in keys if k.startswith(f"play:{PSY}"))
    e.answer([keys.index(key)])
    _resolve(e, e.advance(), {"add": "T079", "take": "T001",
                              "pick": "T005", "otake": "T025"})
    ids = lambda z, p: [e.cdef(c).id for c in e.s.zones[z][p]]
    assert ids("hand", 0) == ["T001"]
    assert ids("shield", 0) == ["T079"]
    assert ids("hand", 1) == ["T025"]
    assert ids("shield", 1) == ["T005"]
    assert ids("graveyard", 0) == [PSY]
