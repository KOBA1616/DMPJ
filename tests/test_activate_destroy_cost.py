"""破壊コスト型 activate（dmc60-011 死神戦鬼ベル・ヘル・デ・バラン）。

攻撃できる時、自分の他のクリーチャーを破壊して、このターン
アンタップされている進化でないクリーチャーを攻撃できるようになる。
"""
import pytest
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import card_yaml_files

B_CARDS = """
cards:
  - id: XB01
    name: 試験ベル
    types: [creature]
    civs: [darkness]
    cost: 5
    power: 11000
    races: [デーモン・コマンド]
    mana: 1
    keywords: [cannot_attack_player]
    text: 攻撃できる時、自分の他のクリーチャーを破壊してもよい。そうしたらこのターン、アンタップされている進化でないクリーチャーを攻撃できる。
    abilities:
    - kind: activate
      cost: {destroy: {zone: bz, owner: you, other: true, filter: {types: [creature]}, count: 1}}
      effect:
      - op: modify
        select: {ref: self}
        mod:
          allow:
          - action: attack_creature
            other: {tapped: false, not_types: [evolution]}
        duration: end_of_turn
  - id: XB02
    name: 試験生贄
    types: [creature]
    civs: [darkness]
    cost: 2
    power: 2000
    races: [テスト]
    mana: 1
    text: ''
  - id: XB03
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
def br(tmp_path_factory):
    p = tmp_path_factory.mktemp("bel") / "b_cards.yaml"
    p.write_text(B_CARDS, encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def test_destroy_cost_activate_grants_untapped_attack(br):
    e = setup(br, {"bz": ["XB01", "XB02"]}, {"bz": ["XB03"], "shield": ["T001"]})
    saw_activate = False
    attacked = False
    for _ in range(60):
        d = e.advance()
        assert d is not None
        ks = [o["key"] for o in d["options"]]
        if any(k.startswith("activate:XB01") for k in ks):
            saw_activate = True
            e.answer([next(i for i, k in enumerate(ks) if k.startswith("activate:XB01"))])
        elif d["kind"] == "choose_cards":
            names = [o.get("name") for o in d["options"]]
            e.answer([names.index("試験生贄")] if "試験生贄" in names else [0])
        elif any(k.startswith("attack:XB01") for k in ks):
            attacked = True
            e.answer([next(i for i, k in enumerate(ks) if k.startswith("attack:XB01"))])
        elif attacked and d["kind"] in ("charge", "main", "attack"):
            break
        elif "pass" in ks:
            e.answer([ks.index("pass")])
        else:
            e.answer([0])
    assert saw_activate and attacked
    assert not any(e.s.cards[c].defn == "XB02" for c in e.bz_tops(0))  # 生贄は破壊
    assert not any(e.s.cards[c].defn == "XB03" for c in e.bz_tops(1))  # 標的はバトルで破壊
