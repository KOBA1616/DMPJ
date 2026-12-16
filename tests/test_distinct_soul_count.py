"""distinct_soul_count 式: 自身と下のカードが持つ異なるソウルの数。

dm25ex3-rp4006「3つの異なるソウルを持っていれば」用。souls 欄と、
旧表現（races にソウル名が混入）の両方を数える。
"""
import pytest
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import card_yaml_files

S_CARDS = """
cards:
  - id: XS01
    name: 試験ホスト
    types: [creature]
    civs: [darkness]
    cost: 5
    power: 5000
    races: [テスト]
    mana: 1
    text: 試験用
  - id: XS02
    name: 試験剣ソウル
    types: [tamaseed]
    civs: [fire]
    cost: 3
    races: [テスト]
    mana: 1
    souls: [剣・ソウル]
    text:
  - id: XS03
    name: 試験魂ソウル
    types: [tamaseed]
    civs: [darkness]
    cost: 4
    races: [テスト]
    mana: 1
    souls: [魂・ソウル]
    text:
  - id: XS04
    name: 試験鏡ソウル旧表現
    types: [tamaseed]
    civs: [nature]
    cost: 2
    races: [テスト, 鏡・ソウル]
    mana: 1
    text:
"""


@pytest.fixture(scope="session")
def sr(tmp_path_factory):
    p = tmp_path_factory.mktemp("soul") / "s_cards.yaml"
    p.write_text(S_CARDS, encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def _host(e):
    return next(c for c in e.bz_tops(0) if e.cdef(c).id == "XS01")


def test_counts_distinct_souls_of_self_and_under(sr):
    e = setup(sr, {"bz": ["XS01", "XS02", "XS03", "XS04"]})
    host = _host(e)
    env = {"you": 0, "self": e.s.ref(host), "vars": {}}
    assert e.eval_expr({"distinct_soul_count": {"ref": "self"}}, env) == 0
    for defn in ("XS02", "XS03"):
        c = next(c for c in e.bz_tops(0) if e.cdef(c).id == defn)
        e.s.cards[host].under.append(c)
        e.s.cards[c].under_of = host
    assert e.eval_expr({"distinct_soul_count": {"ref": "self"}}, env) == 2
    c = next(c for c in e.bz_tops(0) if e.cdef(c).id == "XS04")
    e.s.cards[host].under.append(c)
    e.s.cards[c].under_of = host
    # races 混入の旧表現（鏡・ソウル）も数える
    assert e.eval_expr({"distinct_soul_count": {"ref": "self"}}, env) == 3
    assert e.eval_cond({"cmp": [{"distinct_soul_count": {"ref": "self"}}, ">=", 3]}, env)
