"""アビスベル=ジャシン帝（4コスト、dm26sd1-m004）の検証（2026-12-02 koba 指示で変換）。

- 自分の墓地のアビス・クリーチャーに「アビスラッシュ」を与える: 墓地のアビスは「:rush」で召喚でき、
  付与されたアビスラッシュでも付随処理（プレイヤー攻撃可・ターンの終わりに山札の下）が付く。アビスでない札は出ない。
- 自分の墓地のクリーチャーの召喚コストを2少なくする（最低1）。
"""
import pytest
from conftest import setup
from _conv_cache import full_rules


@pytest.fixture(scope="module")
def rules():
    return full_rules()

AB, JB, MG = "dm26sd1-m004", "dm26ex1-018", "dm20-013"   # アビスベル / ジャビビルブラッド(アビスドラゴン、4) / マグナム(デスパペット)


def _main(e):
    d = e.advance()
    assert d is not None and d["kind"] == "main"
    return d


def test_grant_rush_only_to_abyss(rules):
    e = setup(rules, {"bz": [AB], "graveyard": [JB, MG], "mana": [AB, AB]})
    keys = [o["key"] for o in _main(e)["options"]]
    assert f"play:{JB}:rush" in keys          # 4コストが2マナで（軽減2）
    assert f"play:{MG}:rush" not in keys      # アビスでない


def test_cost_reduced_in_graveyard(rules):
    e = setup(rules, {"bz": [AB], "graveyard": [JB, MG]})
    for defn, want in ((JB, 2), (MG, 2)):
        cid = next(c for c in e.s.zones["graveyard"][0] if e.s.cards[c].defn == defn)
        assert e.chars_ro(cid)["pay_cost"] == want


def test_no_grant_without_source(rules):
    e = setup(rules, {"graveyard": [JB], "mana": [AB, AB, AB, AB]})
    d = e.advance()
    keys = [o["key"] for o in d["options"]] if d and d["player"] == 0 else []
    assert f"play:{JB}:rush" not in keys


def test_granted_rush_goes_bottom_at_end(rules):
    e = setup(rules, {"bz": [AB], "graveyard": [JB], "mana": [AB, AB]})
    d = _main(e)
    keys = [o["key"] for o in d["options"]]
    cid = next(c for c in e.s.zones["graveyard"][0] if e.s.cards[c].defn == JB)
    e.answer([keys.index(f"play:{JB}:rush")])
    saw = False
    for _ in range(120):
        if e.s.cards[cid].zone == "deck":
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and f"attack:{JB}:player" in keys:
            saw = True
        if d["kind"] == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert saw
    assert e.s.cards[cid].zone == "deck" and e.s.zones["deck"][0][-1] == cid
