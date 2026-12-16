"""束置換 replace_batch（dm24ex3-rp1s08 グラディアン・バレット・ドラゴン）。

各ターンに一度、コスト3以下のクリーチャーを1体以上捨てる時、
それらをすべて墓地のかわりに出せる。同じ束では全てに適用され、
別の捨てでは二度目として適用されない。
"""
import pytest
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import card_yaml_files

G_CARDS = """
cards:
  - id: XG01
    name: 試験グラディアン
    types: [creature]
    civs: [fire]
    cost: 5
    power: 7000
    races: [テスト]
    mana: 1
    text: 各ターンに一度、コスト3以下のクリーチャーを捨てる時、すべて出してもよい。
    abilities:
    - kind: replace
      optional: true
      once_per_turn: true
      replace_batch: true
      when: {event: move, from: hand, to: graveyard, reason: discard, subject: {owner: you, filter: {types: [creature], cost_le: 3}}}
      instead:
      - op: move
        select: {ref: event.subject}
        to: bz
        reason: put
      - op: modify
        select: {ref: event.subject}
        mod: {grant: [speed_attacker]}
        duration: end_of_turn
        after_move: true
  - id: XG02
    name: 試験小型
    types: [creature]
    civs: [fire]
    cost: 2
    power: 2000
    races: [テスト]
    mana: 1
    text: ''
  - id: XG03
    name: 試験捨て呪文
    types: [spell]
    civs: [darkness]
    cost: 1
    mana: 1
    text: 手札を2枚捨てる。
    spell:
    - op: discard
      select: {zone: hand, owner: you, count: 2}
    - op: discard
      select: {zone: hand, owner: you, count: 1}
"""


@pytest.fixture(scope="session")
def gr(tmp_path_factory):
    p = tmp_path_factory.mktemp("gradian") / "g_cards.yaml"
    p.write_text(G_CARDS, encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def test_replace_batch_all_enter_once(gr):
    e = setup(gr, {"bz": ["XG01"], "hand": ["XG03", "XG02", "XG02", "XG02"], "mana": ["XG03"]},
              {"shield": ["T001"]})
    for _ in range(80):
        d = e.advance()
        assert d is not None
        ks = [o["key"] for o in d["options"]]
        if any(k.startswith("play:XG03") for k in ks):
            e.answer([next(i for i, k in enumerate(ks) if k.startswith("play:XG03"))])
        elif d["kind"] == "choose_replacement":
            rep = [i for i, k in enumerate(ks) if k.startswith("replace:")]
            e.answer([rep[0] if rep else ks.index("decline")])
        elif d["kind"] == "choose_cards":
            names = [o.get("name") for o in d["options"]]
            idx = [i for i, n in enumerate(names) if n == "試験小型"]
            e.answer(idx[:d["max"]])
        elif d["kind"] in ("main", "attack") and any(e.s.cards[c].defn == "XG03" for c in e.zlist("graveyard", 0)):
            break
        elif "pass" in ks:
            e.answer([ks.index("pass")])
        else:
            e.answer([0])
    small_bz = [c for c in e.bz_tops(0) if e.s.cards[c].defn == "XG02"]
    assert len(small_bz) == 2  # 同時捨ての2体は両方出る
    assert all("speed_attacker" in e.chars(c)["keywords"] for c in small_bz)
    assert sum(1 for c in e.zlist("graveyard", 0) if e.s.cards[c].defn == "XG02") == 1  # 後の1枚は墓地
