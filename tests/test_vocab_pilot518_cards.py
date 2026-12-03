"""語彙パイロット第518弾（cards 側）:
master_bad（マスターB・A・D、pure 2件）を
全件登録する。

- dm24sd1-003 “罰怒“ブランド
  （alias 6件: dm23rp4-tr02 /
  dm23rp4x-tr02 / dmex19-ms07 /
  dmrp02-m02 / dmrp17-a17 / dmrp17-b17。
  いずれも独立 rejects 行なし）
- dmart10-001 オプティマスプライム
  [“罰怒“ブランド]（alias 無し）

形は tests/test_vocab_pilot518.py 参照
（opt_reduce.amount の式対応と
then: destroy_own の追加が本弾の新規点）。

ラウンド552で登録（新規登録2件・差し戻し
0件・alias 畳み込み0件〔6件は partial の
source.aliases に既存〕・stale 0件。
converted 10,556→10,558 / rejects
1,744→1,742）。master_bad は解消。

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
from tests.test_vocab_pilot518 import FORM as T1391  # noqa: E402
from tests.test_vocab_pilot518 import _summon_brand  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
ROOT = Path(__file__).resolve().parents[1]
R = load_rules()
GAP = "master_bad"
BRAND = "dm24sd1-003"
PRIME = "dmart10-001"
ALIASES = ["dm23rp4-tr02", "dm23rp4x-tr02", "dmex19-ms07",
           "dmrp02-m02", "dmrp17-a17", "dmrp17-b17"]

FORM_BRAND = {
    "id": BRAND, "name": "“罰怒“ブランド",
    "types": ["creature"], "civs": ["fire"], "cost": 7,
    "power": 9000, "races": ["ビートジョッキー"], "mana": 1,
    "keywords": ["double_breaker"],
    "abilities": T1391["abilities"],
    "text": ("マスターB・A・D（このクリーチャーを、コストを２少なくし、さらに、このターンに召喚した自分の他の火のクリーチャー１体につき追加で２少なくして召喚してもよい。そうしたら、このターンの終わりに自分のクリーチャーを１体破壊する。ただし、このクリーチャーのコストは０以下にはならない）\n"
             "W・ブレイカー（このクリーチャーはシールドを２つブレイクする）\n"
             "自分の火のクリーチャーすべてに「スピードアタッカー」を与える。（「スピードアタッカー」を持つクリーチャーは召喚酔いしない）"),
}

FORM_PRIME = {
    "id": PRIME, "name": "オプティマスプライム [“罰怒“ブランド]",
    "types": ["creature"], "civs": ["fire"], "cost": 7,
    "power": 9000, "races": ["ビートジョッキー"], "mana": 1,
    "keywords": ["double_breaker"],
    "abilities": T1391["abilities"],
    "text": ("マスターB・A・D（このクリーチャーを、コストを２少なくし、さらに、このターンに召喚した自分の他の火のクリーチャー１体につき追加で２少なくして召喚してもよい。そうしたら、このターンの終わりに自分のクリーチャーを１体破壊する。ただし、このクリーチャーのコストは０以下にはならない）\n"
             "W・ブレイカー\n"
             "自分の火のクリーチャーすべてに「スピードアタッカー」を与える。"),
}


def _reject_rows():
    return [json.loads(x) for x in
            (ROOT / "data/cards/raw/rejects.jsonl")
            .read_text(encoding="utf-8").splitlines() if x.strip()]


def test_family_resolved():
    rows = _reject_rows()
    fam = [r["id"] for r in rows if (r.get("gaps") or []) == [GAP]]
    assert fam == []
    for form in (FORM_BRAND, FORM_PRIME):
        a = find(CONVERTED, form["id"])
        assert a is not None
        assert {k: v for k, v in a.items()
                if k != "source"} == form
        assert not (a.get("source") or {}).get("unsupported")
    a = find(CONVERTED, BRAND)
    assert ((a.get("source") or {}).get("aliases") or []) == ALIASES
    a = find(CONVERTED, PRIME)
    assert ((a.get("source") or {}).get("aliases") or []) == []


def test_identity_not_stale():
    assert canon_id(BRAND) == BRAND
    assert canon_id(PRIME) == PRIME
    assert aliases_for(FORM_BRAND["name"], BRAND) == ALIASES
    assert aliases_for(FORM_PRIME["name"], PRIME) == []


def test_not_registered_anywhere_else():
    for f in ("data/cards/real.yaml",
              "data/cards/real_akashic.yaml",
              "data/cards/real_vocab.yaml",
              "data/cards/real_zone.yaml"):
        for x in (BRAND, PRIME):
            assert find(str(ROOT / f), x) is None, (f, x)
    for x in (BRAND, PRIME):
        assert find(str(PROTO), x) is None


def test_brand_reduce_and_destroy_real(rules=None):
    """実カード: reduce で召喚し（7→5）、
    ターンの終わりに自分のクリーチャーを
    1体選んで破壊する。"""
    e = scenario.build(R, {
        "p0": {"hand": [BRAND], "bz": ["T001"],
               "mana": ["T376", "T005"] + ["T001"] * 8,
               "shield": ["T001"], "deck": ["T001"] * 8},
        "p1": {"shield": ["T001"] * 3},
        "seed": 95})
    played = False
    for _ in range(500):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and played and e.s.active == 1:
            break
        if kind == "main" and f"play:{BRAND}" in keys:
            e.answer([keys.index(f"play:{BRAND}")])
            played = True
        elif kind == "choose_cards" and "reduce" in keys:
            e.answer([keys.index("reduce")])
        elif kind == "choose_cards":
            hit = [i for i, o in enumerate(d["options"])
                   if e.s.cards[o["cid"]].defn == "T001"]
            e.answer(hit[:1] if hit else [0])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("no")])
        elif kind == "order_pending":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert played
    assert any(e.s.cards[c].defn == BRAND
               for c in e.zlist("bz", 0))
    assert any(e.s.cards[c].defn == "T001"
               for c in e.zlist("graveyard", 0))
