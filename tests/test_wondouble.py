"""ワンダブル（dmex18-051 計略の手/陰謀の手）。

両方のコストを払う選択肢で両面の呪文が順に解決する。
片面だけの実行も従来どおりできる。
"""
import pytest
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import card_yaml_files

W_CARDS = """
cards:
  - id: XW01
    wondouble: true
    faces:
    - name: 試験計略
      types: [spell]
      civs: [water]
      cost: 2
      text: 相手のクリーチャーを手札に戻す。
      spell:
      - op: bounce
        select: {zone: bz, owner: opp, filter: {types: [creature]}, count: 1}
    - name: 試験陰謀
      types: [spell]
      civs: [darkness]
      cost: 2
      text: 相手の手札を1枚見ないで捨てさせる。
      spell:
      - op: discard
        select: {zone: hand, owner: opp, count: 1, chooser: random}
    mana: 1
    text: ワンダブル。
  - id: XW02
    name: 試験水マナ
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: ''
    spell: []
  - id: XW03
    name: 試験闇マナ
    types: [spell]
    civs: [darkness]
    cost: 1
    mana: 1
    text: ''
    spell: []
  - id: XW04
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
def wr(tmp_path_factory):
    p = tmp_path_factory.mktemp("wondouble") / "w_cards.yaml"
    p.write_text(W_CARDS, encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def test_wondouble_resolves_both_faces(wr):
    e = setup(wr, {"hand": ["XW01"], "mana": ["XW02", "XW02", "XW03", "XW03"]},
              {"bz": ["XW04"], "hand": ["T001", "T002"], "shield": ["T003"]})
    opp_hand0 = None
    saw = False
    for _ in range(60):
        d = e.advance()
        assert d is not None
        ks = [o["key"] for o in d["options"]]
        if opp_hand0 is None:
            opp_hand0 = len(e.zlist("hand", 1))
        if any(k.endswith(":wondouble") for k in ks):
            saw = True
            e.answer([next(i for i, k in enumerate(ks) if k.endswith(":wondouble"))])
        elif saw and d["kind"] == "charge":
            break
        elif "pass" in ks:
            e.answer([ks.index("pass")])
        else:
            e.answer([0])
    assert saw
    assert not any(e.s.cards[c].defn == "XW04" for c in e.bz_tops(1))  # バウンス
    assert len(e.zlist("hand", 1)) == opp_hand0 + 1  # +1（バウンス）-1（捨てる）+1（相手のドロー）
    assert len(e.zlist("graveyard", 1)) == 1  # 捨てた1枚
    assert sum(1 for c in e.zlist("mana", 0) if e.s.cards[c].tapped) == 4  # 両コスト支払い
