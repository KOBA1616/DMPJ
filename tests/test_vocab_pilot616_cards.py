"""第616弾 battle_lose_stay の実カードテスト。
dmr02-004《マザー・エイリアン》の登録形照合と
実挙動。プロトテスト（tests/test_vocab_pilot616.py）
とは別 invocation で実行すること。踏み台は
プロトテストと同じ（T1446＝光ハンター、T1085＝
強ブロッカー、T686＝手札破壊呪文、T008＝闇マナ）。
登録形は提出形と一致（source 以外）。partial の
text は退化値だったため公式全文で補ってある。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REAL_Y = ROOT / "data" / "cards" / "real.yaml"

TEXT = (
    "マナゾーンに置く時、このカードはタップして置く。\n"
    "自分のハンターはブロックされない。\n"
    "自分のハンターがバトルに負けて破壊される時、墓地に"
    "置くかわりにバトルゾーンにとどまる。\n"
    "相手の呪文の効果または相手のクリーチャーの能力によって、"
    "このクリーチャーが自分の手札から捨てられる時、墓地に"
    "置くかわりに自分のマナゾーンに置いてもよい。")

_HUNTER = {"types": ["creature"], "races": ["ハンター"]}

FORM = {
    "id": "dmr02-004", "name": "マザー・エイリアン",
    "types": ["creature"], "civs": ["light", "water"],
    "cost": 5, "power": 5000, "races": ["エイリアン"],
    "mana": 1, "text": TEXT,
    "abilities": [
        {"kind": "static",
         "affects": {"owner": "you", "filter": _HUNTER},
         "mod": {"grant": ["unblockable"]}},
        {"kind": "replace",
         "when": {"event": "move", "from": "bz",
                  "to": "graveyard", "reason": "destroy",
                  "battle": True,
                  "subject": {"owner": "you", "filter": _HUNTER}},
         "instead": []},
        {"kind": "replace", "zone": "hand", "optional": True,
         "when": {"event": "move", "from": "hand",
                  "to": "graveyard", "reason": "discard",
                  "subject": "self",
                  "cause": {"by": "opp",
                            "kind": ["spell", "ability"]}},
         "instead": [
             {"op": "move",
              "select": {"ref": "self", "count": 1},
              "to": "mana", "reason": "put"}]}],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dmr02_004_form():
    d = find(CONV, "dmr02-004")
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    assert find(REAL_Y, "dmr02-004") is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive_battle_with_tapped_foe(e, max_steps=600):
    foe_attacked = False
    hunter_attacked = False
    charges_p0 = 0
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 0:
            charges_p0 += 1
            if charges_p0 == 2:
                return
        if d["kind"] == "attack" and d["player"] == 1 \
                and not foe_attacked \
                and "attack:T1085:player" in keys:
            e.answer([keys.index("attack:T1085:player")])
            foe_attacked = True
        elif d["kind"] == "attack" and d["player"] == 0 \
                and foe_attacked and not hunter_attacked \
                and "attack:T1446:T1085" in keys:
            e.answer([keys.index("attack:T1446:T1085")])
            hunter_attacked = True
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("自分のターン3の charge に到達しなかった")


def test_dmr02_004_hunter_loses_battle_but_stays(rules):
    """ハンター（2000）がタップ済みの強ブロッカー
    （6000）を攻撃してバトルに負けても、破壊されず
    バトルゾーンにとどまる。"""
    e = setup(rules,
              {"bz": ["dmr02-004", "T1446"], "shield": ["T001"] * 5},
              {"bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive_battle_with_tapped_foe(e)
    assert "T1446" in _defns(e, "bz", 0)
    assert _defns(e, "graveyard", 0) == []
    assert "T1085" in _defns(e, "bz", 1)


def test_dmr02_004_hunter_unblockable(rules):
    """ハンターの攻撃にはブロック決定が提示されず、
    シールドをブレイクする。"""
    e = setup(rules,
              {"bz": ["dmr02-004", "T1446"], "shield": ["T001"] * 5},
              {"bz": ["T1085"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    attacked = False
    saw_block = False
    for _ in range(400):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if attacked and d["kind"] == "charge" and d["player"] == 1:
            break
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked and "attack:T1446:player" in keys:
            e.answer([keys.index("attack:T1446:player")])
            attacked = True
        elif d["kind"] == "block":
            saw_block = True
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert attacked and not saw_block
    assert len(e.zlist("shield", 1)) == 4


def _drive_discard(e, use_replace, max_steps=600):
    saw_replace = False
    cast = False
    answered_replace = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if answered_replace:
            return saw_replace
        if cast and d["kind"] == "charge" and d["player"] == 0:
            return saw_replace
        if d["kind"] == "main" and d["player"] == 1 \
                and "play:T686" in keys:
            e.answer([keys.index("play:T686")])
            cast = True
        elif d["kind"] == "choose_replacement":
            saw_replace = True
            if use_replace:
                idx = next(i for i, k in enumerate(keys)
                           if k.startswith("replace:"))
                e.answer([idx])
                answered_replace = True
            else:
                e.answer([keys.index("decline")])
        elif d["kind"] == "choose_cards":
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") is not None
                   and e.s.cards[o["cid"]].defn == "dmr02-004"]
            e.answer(idx[:1] if idx else list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("自分のターン2の charge に到達しなかった")


def test_dmr02_004_discard_replaced_to_mana(rules):
    """相手の呪文で捨てられる時、かわりにマナゾーンに
    置く（多色なのでタップして置かれる）。"""
    e = setup(rules,
              {"hand": ["dmr02-004"], "shield": ["T001"] * 5},
              {"hand": ["T686"], "mana": ["T008", "T001"],
               "bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_replace = _drive_discard(e, use_replace=True)
    assert saw_replace
    assert _defns(e, "mana", 0) == ["dmr02-004"]
    assert _defns(e, "graveyard", 0) == []
    cid = next(c for c in e.zlist("mana", 0)
               if e.s.cards[c].defn == "dmr02-004")
    assert e.s.cards[cid].tapped is True


def test_dmr02_004_discard_decline(rules):
    """対照: 置換を断れば通常どおり墓地に置かれる。"""
    e = setup(rules,
              {"hand": ["dmr02-004"], "shield": ["T001"] * 5},
              {"hand": ["T686"], "mana": ["T008", "T001"],
               "bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    saw_replace = _drive_discard(e, use_replace=False)
    assert saw_replace
    assert _defns(e, "graveyard", 0) == ["dmr02-004"]
    assert _defns(e, "mana", 0) == []
