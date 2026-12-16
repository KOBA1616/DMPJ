"""gear_ge / gear_le フィルタ: オーラを除く付着物（クロスギア・ドラグハート・ウエポン）の枚数。

crossed_ge はオーラ付着も数えるため、「クロスギアがクロスされているか
ウエポンが装備されていれば」型の条件（dm23ex2-cho006）には gear_ge を使う。
形式内移植（2026-12-15）で形式外スタックから持ち込んだ機構はこれと型印のみ。
"""
import pytest
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import card_yaml_files

G_CARDS = """
cards:
  - id: XG01
    name: 試験オーラ
    types: [aura]
    civs: [nature]
    cost: 2
    power: 3000
    races: [テスト]
    text: 試験用オーラ
  - id: XG02
    name: 試験ドラグハート
    types: [dragheart]
    civs: [nature]
    cost: 4
    power: 0
    races: [テスト]
    text: 試験用ドラグハート
"""


@pytest.fixture(scope="session")
def ar(tmp_path_factory):
    p = tmp_path_factory.mktemp("gear") / "g_cards.yaml"
    p.write_text(G_CARDS, encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def _cid(e, zone, p, defn):
    return next(c for c in e.zlist(zone, p) if e.cdef(c).id == defn)


def test_gear_ge_counts_non_aura_attachments_only(ar):
    e = setup(ar, {"bz": ["T001", "XG01", "XG02"]})
    host = _cid(e, "bz", 0, "T001")
    aura = _cid(e, "bz", 0, "XG01")
    dh = _cid(e, "bz", 0, "XG02")
    e.s.cards[aura].crossed = e.s.ref(host)
    assert e.filter_match(host, {"crossed_ge": 1})
    assert not e.filter_match(host, {"gear_ge": 1})   # オーラだけでは満たさない
    assert e.filter_match(host, {"gear_le": 0})
    e.s.cards[dh].crossed = e.s.ref(host)
    assert e.filter_match(host, {"gear_ge": 1})
    assert e.filter_match(host, {"gear_le": 1})
    assert not e.filter_match(host, {"gear_ge": 2})
