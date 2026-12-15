"""play_free sst_as_if_no_shield（dm26rp3-002 魔王ザダン）。

シールドがあっても、墓地から実行したスーパー・S・トリガー持ちの
追加能力（sst_spell）が使える。
"""
import pytest
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import card_yaml_files

S_CARDS = """
cards:
  - id: XS01
    name: 試験ザダン
    types: [creature]
    civs: [darkness]
    cost: 5
    power: 5000
    races: [テスト]
    mana: 1
    text: 出た時、墓地の闇のカードをコストを支払わずに実行してもよい。SSTならシールドが無いものとして使う。
    abilities:
    - kind: trigger
      when: {event: move, to: bz, subject: self}
      effect:
      - op: may
        body:
        - op: play_free
          select: {zone: graveyard, owner: you, filter: {civs: [darkness]}, count: 1}
          sst_as_if_no_shield: true
          resolve_to: deck
          resolve_position: bottom
  - id: XS02
    name: 試験SST呪文
    types: [spell]
    civs: [darkness]
    cost: 3
    mana: 1
    keywords: [super_s_trigger]
    text: カードを1枚引く。xB カードを2枚引く。
    spell:
    - {op: draw, count: 1}
    sst_spell:
    - {op: draw, count: 2}
"""


@pytest.fixture(scope="session")
def sr(tmp_path_factory):
    p = tmp_path_factory.mktemp("sst") / "s_cards.yaml"
    p.write_text(S_CARDS, encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def test_sst_bonus_with_shields_present(sr):
    e = setup(sr, {"hand": ["XS01"], "graveyard": ["XS02"], "mana": ["XS01", "XS01", "XS01", "XS01", "XS01"],
                   "shield": ["T001", "T002"]}, {"shield": ["T003"]})
    hand0 = None
    for _ in range(60):
        d = e.advance()
        assert d is not None
        ks = [o["key"] for o in d["options"]]
        if hand0 is None:
            hand0 = len(e.zlist("hand", 0))
        if any(k.startswith("play:XS01") for k in ks):
            e.answer([next(i for i, k in enumerate(ks) if k.startswith("play:XS01"))])
        elif d["kind"] == "yes_no":
            e.answer([ks.index("yes")])
        elif d["kind"] in ("charge", "main") and any(e.s.cards[c].defn == "XS01" for c in e.bz_tops(0)) \
                and not any(e.s.cards[c].defn == "XS02" for c in e.zlist("graveyard", 0)):
            break
        elif "pass" in ks:
            e.answer([ks.index("pass")])
        else:
            e.answer([0])
    # 呪文は山札の下へ、通常1枚＋SST追加2枚引いている
    assert e.s.cards[e.zlist("deck", 0)[-1]].defn == "XS02"
    assert len(e.zlist("hand", 0)) >= hand0 + 2
