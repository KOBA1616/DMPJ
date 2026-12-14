"""形式外機構の解禁（2026-12-15 ユーザー決定）: 超次元・超GRゾーンの実挙動。

- ゾーン hyper（超次元）・gr（超GR）は data/rules/zones.yaml に既存。
- サイキック・ドラグハートはバトルゾーン以外のゾーンへ行く代わりに超次元ゾーンへ戻る。
- GRクリーチャーはバトルゾーン以外のゾーンへ行く代わりに超GRゾーンの一番下へ戻る。
- 型印 dragheart / aura を CARD_TYPES に追加（psychic / gr は既存）。
- 変換側の形式定義（convert_cards.OUT_OF_FORMAT・変換プロンプト）も解禁に合わせて更新済み。
"""
from pathlib import Path

import pytest
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import card_yaml_files

X_CARDS = """
cards:
  - id: XZ01
    name: 試験サイキック
    types: [creature, psychic]
    civs: [water]
    cost: 5
    power: 5000
    races: [サイバーロード]
    text: サイキック・クリーチャー（試験用）
  - id: XZ02
    name: 試験GR
    types: [creature, gr]
    civs: [fire]
    cost: 3
    power: 3000
    races: [ビーストフォーク]
    text: GRクリーチャー（試験用）
  - id: XZ03
    name: 試験ドラグハート
    types: [dragheart]
    civs: [fire]
    cost: 4
    text: ドラグハート・ウエポン（試験用）
  - id: XZ04
    name: 試験オーラ
    types: [aura]
    civs: [nature]
    cost: 2
    text: オーラ（試験用）
  - id: XZ05
    name: 試験デュエルメイト
    types: [creature, duelmate]
    civs: [light]
    cost: 2
    power: 2500
    races: [シュタイン]
    text: デュエルメイト・クリーチャー（試験用）
  - id: XZ06
    name: 試験超次元許可
    types: [creature]
    civs: [water]
    cost: 2
    power: 2000
    races: [サイバーロード]
    text: 自分の超次元ゾーンからクリーチャーを召喚してもよい。（試験用）
    abilities:
      - kind: static
        affects: {zone: hyper, owner: you, filter: {types: [creature]}}
        mod: {allow: [summon_from_hyper]}
  - id: XZ07
    name: 試験パンドラ
    types: [creature]
    civs: [light]
    cost: 4
    power: 4000
    races: [エイリアン]
    text: パンドラ・シフト（試験用）
    pandora_shift: {cost: 2, civs: [light]}
"""


@pytest.fixture(scope="session")
def xr(tmp_path_factory):
    p = tmp_path_factory.mktemp("extra_zones") / "x_cards.yaml"
    p.write_text(X_CARDS, encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def _cid(e, zone, p, defn):
    return next(c for c in e.zlist(zone, p) if e.cdef(c).id == defn)


def _move(e, cid, to, reason="destroy"):
    return e._apply_one({"ev": "move", "subject": e.s.ref(cid), "to": to, "reason": reason})


def test_psychic_destroyed_returns_to_hyper(xr):
    e = setup(xr, {"bz": ["XZ01"]})
    cid = _cid(e, "bz", 0, "XZ01")
    out = _move(e, cid, "graveyard")
    assert e.s.cards[cid].zone == "hyper"
    assert cid in e.zlist("hyper", 0)
    assert out[0]["to"] == "hyper" and out[0]["reason"] == "destroy"


def test_psychic_returned_to_hand_goes_to_hyper(xr):
    e = setup(xr, {"bz": ["XZ01"]})
    cid = _cid(e, "bz", 0, "XZ01")
    _move(e, cid, "hand", reason="return")
    assert e.s.cards[cid].zone == "hyper"


def test_dragheart_leaving_returns_to_hyper(xr):
    e = setup(xr, {"bz": ["XZ03"]})
    cid = _cid(e, "bz", 0, "XZ03")
    _move(e, cid, "graveyard")
    assert e.s.cards[cid].zone == "hyper"


def test_gr_destroyed_returns_to_gr_bottom(xr):
    e = setup(xr, {"bz": ["XZ02"], "gr": ["XZ02", "XZ02"]})
    cid = _cid(e, "bz", 0, "XZ02")
    out = _move(e, cid, "graveyard")
    assert e.s.cards[cid].zone == "gr"
    assert e.zlist("gr", 0)[-1] == cid   # 超GRゾーンの一番下
    assert out[0]["to"] == "gr"


def test_normal_creature_still_goes_to_graveyard(xr):
    e = setup(xr, {"bz": ["T001"]})
    cid = _cid(e, "bz", 0, "T001")
    _move(e, cid, "graveyard")
    assert e.s.cards[cid].zone == "graveyard"


def test_extra_zone_cards_can_enter_bz(xr):
    e = setup(xr, {"hyper": ["XZ01"], "gr": ["XZ02"]})
    psy = _cid(e, "hyper", 0, "XZ01")
    gr = _cid(e, "gr", 0, "XZ02")
    _move(e, psy, "bz", reason="put")
    _move(e, gr, "bz", reason="summon")
    assert e.s.cards[psy].zone == "bz"
    assert e.s.cards[gr].zone == "bz"


def test_type_marks_parse(xr):
    assert xr.cards["XZ03"].types == ["dragheart"]
    assert xr.cards["XZ04"].types == ["aura"]


def test_duelmate_destroyed_returns_to_hyper(xr):
    e = setup(xr, {"bz": ["XZ05"]})
    cid = _cid(e, "bz", 0, "XZ05")
    _move(e, cid, "graveyard")
    assert e.s.cards[cid].zone == "hyper"


def test_summon_from_hyper_option(xr):
    # 超次元ゾーンのクリーチャーは許可が無ければ実行選択肢に出ず、
    # summon_from_hyper 許可（常在）がある時だけ通常コストで出せる
    e = setup(xr, {"hyper": ["XZ01"], "mana": ["XZ01"] * 5})
    assert "play:XZ01:hyper" not in [o["key"] for o in e._play_options(0)]
    e = setup(xr, {"bz": ["XZ06"], "hyper": ["XZ01"], "mana": ["XZ01"] * 5})
    assert "play:XZ01:hyper" in [o["key"] for o in e._play_options(0)]


def test_pandora_shift_option(xr):
    e = setup(xr, {"hand": ["XZ07"], "mana": ["XZ05", "XZ05"]})
    assert "play:XZ07:pandora" in [o["key"] for o in e._play_options(0)]
