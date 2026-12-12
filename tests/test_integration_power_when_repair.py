# -*- coding: utf-8 -*-
"""統合移植（2026-12-12）: battle_power → power_when 修復（resync ラウンド805）。

第771弾の知見: 「攻撃中、墓地のX1枚につき+1000」は既存の
`power_when {when: attacking, count: {...}}` が正しい形で、
battle_power はバトル中にしか付かない近似だった。
resync 側で修復した13箇所のうち、main に既に power_when だった
dmbd15-se6 を除く12箇所を main cc7917d4 へ移植した
（パッチはラウンド805の converted.yaml 差分から dmbd15-se6 の
hunk を除いたもの）。dm01-008 / 32-sec001 の stale 行は
main の rejects には既に無かったため対象外。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from tests._conv_cache import all_cards, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

TARGETS = [
    "dmex17-cho01", "dmbd15-se6", "dm32-s08", "dmc62-010", "dmc67-s03",
    "dmd07-009", "dm23sd1-009", "dmpcd01-r06", "dm24ex2-068", "dmex12-007",
    "dm25ex3-tf04", "dm25ex3-tf05", "dm25ex3-rp1tr7",
]


def _find_subtree(cid):
    """top-level カードまたはツインパクト面の dict を返す。"""
    found = []

    def walk(o):
        if isinstance(o, dict):
            if o.get("id") == cid:
                found.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    for c in all_cards(CONV):
        walk(c)
    assert len(found) == 1, (cid, len(found))
    return found[0]


def _mods(o):
    """subtree 内のすべての mod dict を集める。"""
    out = []

    def walk(x):
        if isinstance(x, dict):
            if "mod" in x and isinstance(x["mod"], dict):
                out.append(x["mod"])
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(o)
    return out


def test_integration_repair_all_power_when():
    """修復後: 対象13件は power_when（when: attacking）で、
    abilities 内に battle_power が残っていない（notes の言及は除く）。"""
    for cid in TARGETS:
        card = _find_subtree(cid)
        mods = _mods(card)
        assert mods, cid
        assert not any("battle_power" in m for m in mods), cid
        assert any(m.get("power_when", {}).get("when") == "attacking"
                   for m in mods), cid


def test_integration_repair_stale_absent():
    """dm01-008 / 32-sec001 は rejects に無い（alias の stale 行）。"""
    text = REJECTS.read_text(encoding="utf-8")
    assert '"id": "dm01-008"' not in text
    assert '"id": "32-sec001"' not in text


# ---------- 実カード挙動の spot-check ----------

RUPIA = "dm24ex1-087"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _attack_setup(rules, p0_bz, p1_bz, p0_extra=None):
    p0 = {"bz": p0_bz, "shield": ["T001"] * 5}
    p1 = {"bz": p1_bz, "shield": ["T001"] * 5}
    if p0_extra:
        p0.update(p0_extra)
    e = setup(rules, p0, p1, filler="T001", deck_size=20)
    for c in e.bz_tops(0):
        e.s.cards[c].entered_turn = -1
    return e


def _power_while_attacking(rules, attacker, gy_cards):
    """攻撃宣言の直後（block / choose_shields 決定の時点。バトルはまだ無い）
    に攻撃クリーチャーのパワーを読む。"""
    e = _attack_setup(rules, [attacker], ["T001"],
                      p0_extra={"graveyard": list(gy_cards)})
    d = e.advance()
    assert d is not None and d["kind"] == "attack", d
    keys = [o["key"] for o in d["options"]]
    assert f"attack:{attacker}:player" in keys
    e.answer([keys.index(f"attack:{attacker}:player")])
    d = e.advance()
    assert d is not None and d["kind"] in ("block", "choose_shields"), d
    return e, e.chars_ro(_bz_cid(e, 0, attacker))["power"]


def test_integration_repair_dmex17_cho01_power_when_attacking(rules):
    """実カード: 攻撃中、墓地の火2枚でパワー 6000+2000=8000。"""
    _, power = _power_while_attacking(rules, "dmex17-cho01", ["T914"] * 2)
    assert power == 8000


def test_integration_repair_dmbd15_se6_power_when_attacking(rules):
    """実カード: 攻撃中、墓地のファイアー・バード2体で 6000+2000=8000。"""
    _, power = _power_while_attacking(rules, "dmbd15-se6", [RUPIA] * 2)
    assert power == 8000


def test_integration_repair_dm25ex3_tf04_grant_power_when_attacking(rules):
    """実カード（付与型）: 別の味方が攻撃する時、その味方のパワーが
    墓地の火2枚で 2000+2000=4000 になる。付与元自身は攻撃していないので
    13000 のまま。"""
    e = _attack_setup(rules, ["dm25ex3-tf04", "T001"], ["T001"],
                      p0_extra={"graveyard": ["T914"] * 2})
    d = e.advance()
    assert d is not None and d["kind"] == "attack", d
    keys = [o["key"] for o in d["options"]]
    assert "attack:T001:player" in keys
    e.answer([keys.index("attack:T001:player")])
    d = e.advance()
    assert d is not None and d["kind"] in ("block", "choose_shields"), d
    assert e.chars_ro(_bz_cid(e, 0, "T001"))["power"] == 4000
    assert e.chars_ro(_bz_cid(e, 0, "dm25ex3-tf04"))["power"] == 13000
