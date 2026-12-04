"""語彙パイロット第622弾: trigger_when_attacking_creature
（《闘気の棘》「このクリーチャーがクリーチャーを攻撃する時、
そのターンの終わりまで、このクリーチャーのパワーは+3000される」、
pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 攻撃先がクリーチャーであることの照合は when の target: creature
  （events.py _match_when。「player」か「creature」）。
  登録先例は dm20-028 エンドブリンガー・ドラグーン
  （when: {event: attack, subject: self, target: creature}）。
- 効果は trigger → modify {power: 3000, duration: end_of_turn}
  （dmc42-086 の出た時誘発→modify と同形）。
- partial の注記「攻撃イベントの対象を when でも cond でも
  照合できない」は古い判定。target: creature は when で
  照合できる。
- T1547 闘気型: dm11-052 と同形。
踏み台: T001（パワー2000のバニラ。シールド役）、T980
（パワー5000。攻撃対象役＝+3000が無ければ勝てない相手）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1547 = ("このクリーチャーがクリーチャーを攻撃する時、そのターンの"
             "終わりまで、このクリーチャーのパワーは+3000される。")

FORM_1547 = {
    "id": "T1547", "name": "T1547 闘気型",
    "types": ["creature"], "civs": ["nature"],
    "cost": 4, "power": 3000, "races": ["ビーストフォーク"],
    "mana": 1, "text": TEXT_1547,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self",
                  "target": "creature"},
         "effect": [
             {"op": "modify",
              "select": {"ref": "self"},
              "mod": {"power": 3000},
              "duration": "end_of_turn"}]},
    ],
}

TOUKI = "T1547"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot622_parse_and_skeleton():
    d = find(PROTO, "T1547")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1547
    parse_card(d, TABLES)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _attack_setup(rules, p0_bz, p1_bz):
    e = setup(rules,
              {"bz": p0_bz, "shield": ["T001"] * 5},
              {"bz": p1_bz, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    for c in e.bz_tops(0):
        e.s.cards[c].entered_turn = -1
    return e


def _drive_attack(e, attack_key, max_steps=500):
    """attack_key で攻撃し、相手の charge 決定まで進める。"""
    attacked = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if attacked and d["kind"] == "charge" and d["player"] == 1:
            return
        if d["kind"] == "attack" and d["player"] == 0 \
                and not attacked and attack_key in keys:
            e.answer([keys.index(attack_key)])
            attacked = True
        elif d["kind"] == "yes_no":
            e.answer([keys.index("yes")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("相手の charge 決定に到達しなかった")


def test_pilot622_attack_creature_power_up(rules):
    """クリーチャーを攻撃すると +3000: パワー5000の
    T980 に勝ち、ターン終了時には 3000 に戻る。
    （T980 はタップしておく。アンタップ状態の
    クリーチャーは攻撃対象にならない。）"""
    e = _attack_setup(rules, [TOUKI], ["T980"])
    e.s.cards[_bz_cid(e, 1, "T980")].tapped = True
    _drive_attack(e, f"attack:{TOUKI}:T980")
    assert "T980" in _defns(e, "graveyard", 1)
    assert TOUKI in _defns(e, "bz", 0)
    assert e.chars_ro(_bz_cid(e, 0, TOUKI))["power"] == 3000


def test_pilot622_attack_player_no_power_up(rules):
    """対照: プレイヤーを攻撃する時は誘発せず、
    シールド選択時点でパワー 3000 のまま。"""
    e = _attack_setup(rules, [TOUKI], ["T001"])
    d = e.advance()
    assert d is not None and d["kind"] == "attack", d
    keys = [o["key"] for o in d["options"]]
    assert f"attack:{TOUKI}:player" in keys
    e.answer([keys.index(f"attack:{TOUKI}:player")])
    # ブロッカーがいないので次はシールド選択。
    # その時点でパワーを読む。
    d = e.advance()
    assert d is not None and d["kind"] in ("block", "choose_shields"), d
    assert e.chars_ro(_bz_cid(e, 0, TOUKI))["power"] == 3000
