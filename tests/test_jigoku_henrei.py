"""地獄返霊（dm36-005 殲滅の英雄ハンニバルZ）の変換イディオム。

攻撃誘発＋任意で墓地4枚を好きな順序で山札の一番下へ置き、そうした場合のみ
能力（相手クリーチャー1体破壊）を使う。墓地が4枚未満では誘発自体しない
（count: 4 の部分移動で能力だけ発動する誤りを防ぐ）。
"""
import pytest
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import card_yaml_files

J_CARDS = """
cards:
  - id: XJ01
    name: 試験ハンニバル
    types: [creature]
    civs: [darkness]
    cost: 7
    power: 7000
    races: [テスト]
    mana: 1
    text: 地獄返霊４ / 相手のクリーチャーを１体破壊する。
    keywords: [double_breaker]
    abilities:
    - kind: trigger
      when: {event: attack, subject: self}
      if: {cmp: [{count: {zone: graveyard, owner: you}}, '>=', 4]}
      effect:
      - op: may
        body:
        - op: move
          select: {zone: graveyard, owner: you, count: 4}
          to: deck
          reason: put
          position: bottom
          order: choose
          as: paid
        - op: if
          cond: {exists: {ref: paid}}
          then:
          - op: destroy
            select: {zone: bz, owner: opp, filter: {types: [creature]}, count: 1}
"""


@pytest.fixture(scope="session")
def jr(tmp_path_factory):
    p = tmp_path_factory.mktemp("jigoku") / "j_cards.yaml"
    p.write_text(J_CARDS, encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def _attack_player(e, use_may=True):
    """攻撃宣言から誘発解決・シールドブレイク後の charge まで進める。"""
    seen_yes_no = False
    for _ in range(40):
        d = e.advance()
        assert d is not None
        ks = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and "attack:XJ01:player" in ks and not seen_yes_no:
            e.answer([ks.index("attack:XJ01:player")])
        elif d["kind"] == "yes_no":
            seen_yes_no = True
            e.answer([ks.index("yes" if use_may else "no")])
        elif d["kind"] == "order_cards":
            e.answer(list(range(len(ks))))
        elif d["kind"] in ("charge", "main"):
            return seen_yes_no
        else:
            e.answer([0])
    raise AssertionError("did not reach charge/main")


def test_jigoku_pays_four_and_destroys(jr):
    e = setup(jr, {"bz": ["XJ01"], "graveyard": ["T001", "T002", "T003", "T004"]},
              {"bz": ["T005"], "shield": ["T006", "T007"]})
    assert _attack_player(e, use_may=True)
    assert e.bz_tops(1) == []  # T005 破壊
    assert [c.defn for c in e.s.cards if c.zone == "graveyard" and c.owner == 0] == []
    assert [e.s.cards[c].defn for c in e.zlist("deck", 0)[-4:]] == ["T001", "T002", "T003", "T004"]


def test_jigoku_declined_does_not_destroy(jr):
    e = setup(jr, {"bz": ["XJ01"], "graveyard": ["T001", "T002", "T003", "T004"]},
              {"bz": ["T005"], "shield": ["T006", "T007"]})
    assert _attack_player(e, use_may=False)
    assert [e.s.cards[c].defn for c in e.bz_tops(1)] == ["T005"]
    assert len([c for c in e.s.cards if c.zone == "graveyard" and c.owner == 0]) == 4


def test_jigoku_needs_four_in_graveyard(jr):
    e = setup(jr, {"bz": ["XJ01"], "graveyard": ["T001", "T002", "T003"]},
              {"bz": ["T005"], "shield": ["T006", "T007"]})
    assert not _attack_player(e, use_may=True)  # 誘発しない（yes_no が出ない）
    assert [e.s.cards[c].defn for c in e.bz_tops(1)] == ["T005"]
    assert len([c for c in e.s.cards if c.zone == "graveyard" and c.owner == 0]) == 3
