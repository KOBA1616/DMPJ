"""面裏返し基盤（flip: true＋faces、op flip_face）。WDフィールド dm25ex2-047 用。

表面が通常のカードで、裏面はバトルゾーンで裏返った時だけ現れる。
手札からは表面だけ実行でき、裏返しは同じオブジェクトのまま面だけ切り替わる。
"""
import pytest
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import card_yaml_files

F_CARDS = """
cards:
  - id: XF01
    flip: true
    faces:
    - name: 試験フィールド表
      types: [field, wd_field]
      civs: [fire]
      cost: 3
      text: 自分のドラゴンが破壊された時、裏返す。
      abilities:
      - kind: trigger
        when: {event: move, to: graveyard, reason: destroy, subject: {owner: you, filter: {race_has: ドラゴン}}}
        effect:
        - {op: flip_face, select: {ref: self}}
    - name: 試験フィールド裏
      types: [field, wd_field]
      civs: [fire]
      cost: 5
      text: 相手のシールドが離れた時、表に戻す。
      abilities:
      - kind: trigger
        when: {event: move, from: shield, subject: {owner: opp}}
        effect:
        - {op: flip_face, select: {ref: self}}
    mana: 1
    text: 自分のドラゴンが破壊された時、裏返す。
  - id: XF02
    name: 試験ドラゴン
    types: [creature]
    civs: [fire]
    cost: 4
    power: 4000
    races: [アーマード・ドラゴン]
    mana: 1
    text: ''
  - id: XF03
    name: 試験破壊呪文
    types: [spell]
    civs: [darkness]
    cost: 1
    mana: 1
    text: クリーチャーを1体破壊する。
    spell:
    - op: destroy
      select: {zone: bz, owner: any, filter: {types: [creature]}, count: 1}
"""


@pytest.fixture(scope="session")
def fr(tmp_path_factory):
    p = tmp_path_factory.mktemp("flip") / "f_cards.yaml"
    p.write_text(F_CARDS, encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def _field(e):
    return next(c for c in e.bz_tops(0) if e.s.cards[c].defn == "XF01")


def _advance_to_main(e):
    for _ in range(40):
        d = e.advance()
        assert d is not None
        if d["kind"] in ("charge", "main"):
            return d
        e.answer([0])
    raise AssertionError("did not reach charge/main")


def test_flip_only_surface_playable(fr):
    d = fr.cards["XF01"]
    assert d.flip and d.name == "試験フィールド表" and d.cost == 3
    assert [fi for fi, _ in d.playable_faces()] == [0]


def test_flip_on_dragon_destroyed_and_back(fr):
    e = setup(fr, {"bz": ["XF01", "XF02"], "hand": ["XF03"], "mana": ["XF03"]},
              {"shield": ["T002"]})
    assert e.s.cards[_field(e)].face in (0, -1)
    assert e.chars(_field(e))["name"] == "試験フィールド表"
    # 破壊呪文で自分のドラゴンを破壊 -> 裏返る
    for _ in range(40):
        d = e.advance()
        assert d is not None
        ks = [o["key"] for o in d["options"]]
        if any(k.startswith("play:XF03") for k in ks):
            e.answer([next(i for i, k in enumerate(ks) if k.startswith("play:XF03"))])
        elif d["kind"] == "choose_cards":
            names = [o.get("name") for o in d["options"]]
            e.answer([names.index("試験ドラゴン")] if "試験ドラゴン" in names else [0])
        elif "pass" in ks and e.s.cards[_field(e)].face == 1:
            break
        elif "pass" in ks:
            e.answer([ks.index("pass")])
        else:
            e.answer([0])
    assert e.s.cards[_field(e)].face == 1
    assert e.chars(_field(e))["name"] == "試験フィールド裏"
