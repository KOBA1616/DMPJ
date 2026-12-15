"""first_be_chosen_protection＋mana_all_civs filter/if（dm23ex3-005 リベルラ）。

各ターン、はじめて相手の効果で選ばれる時は候補から外れて保護を消費し、
2回目の相手選択では選べる。無色（裏向き）マナの全文明扱いは
mana_all_civs の filter/if で条件付きにできる。
"""
import pytest
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import card_yaml_files

L_CARDS = """
cards:
  - id: XL01
    name: 試験リベルラ
    types: [creature]
    civs: [water]
    cost: 6
    power: 6000
    races: [テスト]
    mana: 1
    text: 各ターン、はじめて相手の効果で選べない。水晶武装4で無色マナを全文明扱い。
    abilities:
    - kind: static
      affects: self
      mod: {first_be_chosen_protection: true}
    - kind: static
      mana_all_civs:
        for: {types: [spell]}
        filter: {colorless: true}
        if: {cmp: [{count: {zone: mana, owner: you, filter: {face_down: true}}}, '>=', 4]}
  - id: XL02
    name: 試験破壊呪文
    types: [spell]
    civs: [darkness]
    cost: 1
    mana: 1
    text: クリーチャーを1体破壊する。
    spell:
    - op: destroy
      select: {zone: bz, owner: any, filter: {types: [creature]}, count: 1}
  - id: XL03
    name: 試験標的
    types: [creature]
    civs: [light]
    cost: 3
    power: 3000
    races: [テスト]
    mana: 1
    text: ''
"""


@pytest.fixture(scope="session")
def lr(tmp_path_factory):
    p = tmp_path_factory.mktemp("liberla") / "l_cards.yaml"
    p.write_text(L_CARDS, encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def _cast_destroy(e):
    for _ in range(60):
        d = e.advance()
        assert d is not None
        ks = [o["key"] for o in d["options"]]
        if any(k.startswith("play:XL02") for k in ks):
            e.answer([next(i for i, k in enumerate(ks) if k.startswith("play:XL02"))])
        elif d["kind"] == "choose_cards":
            names = [o.get("name") for o in d["options"]]
            return names
        elif "pass" in ks:
            e.answer([ks.index("pass")])
        else:
            e.answer([0])
    raise AssertionError("no choose_cards")


def test_first_chosen_protection_consumed_once(lr):
    e = setup(lr, {"bz": ["XL01", "XL03"], "shield": ["T001"]},
              {"hand": ["XL02", "XL02"], "mana": ["XL02", "XL02"], "shield": ["T002"]})
    casts = 0
    for _ in range(80):
        d = e.advance()
        assert d is not None
        ks = [o["key"] for o in d["options"]]
        if any(k.startswith("play:XL02") for k in ks):
            casts += 1
            e.answer([next(i for i, k in enumerate(ks) if k.startswith("play:XL02"))])
            if casts == 1:
                # 1回目: リベルラは選べず標的が破壊される（候補1体で自動選択）
                for _ in range(20):
                    d2 = e.advance()
                    assert d2 is not None
                    ks2 = [o["key"] for o in d2["options"]]
                    if d2["kind"] in ("charge", "main", "attack"):
                        break
                    e.answer([ks2.index("pass")] if "pass" in ks2 else [0])
                assert any(e.s.cards[c].defn == "XL01" for c in e.bz_tops(0))
                assert not any(e.s.cards[c].defn == "XL03" for c in e.bz_tops(0))
        elif casts == 2 and d["kind"] in ("charge", "main", "attack"):
            break
        elif "pass" in ks:
            e.answer([ks.index("pass")])
        else:
            e.answer([0])
    assert casts == 2
    # 2回目: 保護は消費済みでリベルラが破壊される
    assert not any(e.s.cards[c].defn == "XL01" for c in e.bz_tops(0))
