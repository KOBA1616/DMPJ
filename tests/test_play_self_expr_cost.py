"""play_self の式コスト（dm25ex3-rp4dm1）: 8−攻撃中クリーチャーのコスト、下限1。"""
import pytest
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import card_yaml_files

P_CARDS = """
cards:
  - id: XP01
    name: 試験攻撃者
    types: [creature]
    civs: [fire]
    cost: 3
    power: 3000
    races: [テスト]
    mana: 1
    text: 試験用
  - id: XP02
    name: 試験D・D・D
    types: [creature]
    civs: [light, fire, nature]
    cost: 8
    power: 13000
    races: [テスト]
    mana: 1
    text: D・D・D[cc08]（コストは攻撃中のクリーチャーのコストの数少なくなる）
    abilities:
    - kind: declare
      zone: hand
      when: {event: attack, subject: {owner: you, filter: {types: [creature]}}}
      effect:
      - op: may
        body:
        - op: play_self
          cost: {max: [1, {sum: [8, {mul: [-1, {cost_of: event.subject}]}]}]}
          civs: []
          via: d_d_d
"""


@pytest.fixture(scope="session")
def pr(tmp_path_factory):
    p = tmp_path_factory.mktemp("playself") / "p_cards.yaml"
    p.write_text(P_CARDS, encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def test_expr_cost_evaluates(pr):
    e = setup(pr, {"bz": ["XP01"], "hand": ["XP02"]})
    atk = next(c for c in e.bz_tops(0) if e.cdef(c).id == "XP01")
    env = {"you": 0, "self": e.s.ref(atk), "event": {"subject": e.s.ref(atk)}, "vars": {}}
    expr = {"max": [1, {"sum": [8, {"mul": [-1, {"cost_of": "event.subject"}]}]}]}
    assert e.eval_expr(expr, env) == 5


def test_ddd_with_expr_cost_enters_paying_reduced(pr):
    # 攻撃者コスト3 → D・D・Dコスト5（無色）。マナ5枚で出せる
    e = setup(pr, {"bz": ["XP01"], "hand": ["XP02"],
                   "mana": ["XP01", "XP01", "XP01", "XP01", "XP01"]},
              {"shield": ["T006"]})
    for _ in range(40):
        d = e.advance()
        assert d is not None
        ks = [o["key"] for o in d["options"]]
        if "XP02" in [e.cdef(c).id for c in e.bz_tops(0)]:
            break
        if "attack:XP01:player" in ks:
            e.answer([ks.index("attack:XP01:player")])
        elif d["kind"] == "yes_no":
            e.answer([ks.index("yes")])
        elif "pass" in ks and d["kind"] in ("charge", "main"):
            e.answer([ks.index("pass")])
        else:
            e.answer([0])
    assert "XP02" in [e.cdef(c).id for c in e.bz_tops(0)]
