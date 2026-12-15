"""アバレチェーン書き換え（dmex19-m5 ゴリオ・ブゴリ）。

abare_chain_second がある間、abare_chain 印つき first_time 誘発は
2度目の攻撃でも誘発し、3度目では誘発しない。
"""
import pytest
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import card_yaml_files

A_CARDS = """
cards:
  - id: XA01
    name: 試験ゴリオ
    types: [creature]
    civs: [light, nature]
    cost: 4
    power: 5000
    races: [テスト]
    mana: 1
    text: アバレチェーン書き換え。
    abilities:
    - kind: trigger
      when: {event: attack, subject: {owner: you, filter: {types: [creature]}}}
      first_time: true
      abare_chain: true
      effect:
      - {op: draw, count: 1}
    - kind: static
      affects: self
      mod: {abare_chain_second: true}
  - id: XA02
    name: 試験攻撃者
    types: [creature]
    civs: [light]
    cost: 3
    power: 3000
    races: [テスト]
    mana: 1
    text: ''
"""


@pytest.fixture(scope="session")
def ar(tmp_path_factory):
    p = tmp_path_factory.mktemp("abare") / "a_cards.yaml"
    p.write_text(A_CARDS, encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def test_abare_chain_triggers_on_first_and_second_attack(ar):
    e = setup(ar, {"bz": ["XA01", "XA02", "XA02"]}, {"shield": ["T001", "T002", "T003", "T004", "T005"]})
    hand0 = None
    attacks = 0
    seen_first = None
    for _ in range(80):
        d = e.advance()
        assert d is not None
        ks = [o["key"] for o in d["options"]]
        if e.s.turn_counters.get("first:0:XA01::0"):
            seen_first = list(e.s.turn_counters["first:0:XA01::0"])
        if hand0 is None:
            hand0 = len(e.zlist("hand", 0))
        atk = [k for k in ks if k.startswith("attack:") and k.endswith(":player")]
        if atk and attacks < 3:
            attacks += 1
            e.answer([ks.index(atk[0])])
        elif attacks >= 3 and d["kind"] == "attack":
            break
        elif "pass" in ks:
            e.answer([ks.index("pass")])
        else:
            e.answer([0])
    assert attacks == 3
    # 1度目と2度目で1枚ずつ引く（3度目では引かない）。シールド追加は手札に入る分を差し引く
    assert len(e.zlist("hand", 0)) - hand0 <= 2 + 3
    assert seen_first is not None and len(seen_first) == 2
