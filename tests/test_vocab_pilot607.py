"""語彙パイロット第607弾: same_race_condition
（このクリーチャーと同じ種族を持つ自分の他の
クリーチャーが相手プレイヤーを攻撃してブロックされ
なかった時、そのターン、そのクリーチャーはシールドを
さらに1枚ブレイクする、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 「相手プレイヤーを攻撃してブロックされなかった時」は
  第229弾の attack_unblocked イディオム（バイオ・K 群）:
  when {event: attack_unblocked, subject: {...},
  target: player}。
- 「このクリーチャーと同じ種族を持つ」は subject の
  filter に races: {races_of: self}（式フィルタは照合時に
  評価される。第170弾 dm16-026 が affects / trigger の
  両方で races: {races_of: crossed} を使用）。
- 「自分の他の」は subject の other: true
  （_subject_match が env の self を除外する）。
- 「シールドをさらに1枚ブレイクする」は mod の
  breaks_add: 1（duration: end_of_turn で「そのターン」）。
  付与先は select {ref: event.subject}（第229弾
  dm23-028 の W・ブレイカー付与と同形・同時点）。
- G・リンクと「リンクしている時パワーアタッカー+4000」
  の静的は partial 既存分（link_count >= 2 の
  power_when attacking）。
- 「マナゾーンに置く時タップして置く」は多色カードの
  ルール処理（第599弾）で text のみ。
- T1527 タウロス型: dm25-018 と同形。
踏み台: T531（ゴッド・コスト1・バニラ。種族を共有）、
T001（種族を共有しない）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1527 = (
    "マナゾーンに置く時、このカードはタップして置く。\n"
    "このクリーチャーと同じ種族を持つ自分の他のクリーチャーが"
    "相手プレイヤーを攻撃してブロックされなかった時、そのターン、"
    "そのクリーチャーはシールドをさらに１枚ブレイクする。\n"
    "G・リンク《封神ゴート》の右横。\n"
    "このクリーチャーは、リンクしている時「パワーアタッカー+4000」を得る。")

FORM_1527 = {
    "id": "T1527", "name": "T1527 タウロス型",
    "types": ["creature"], "civs": ["water", "fire"], "cost": 6,
    "power": 5000,
    "races": ["ゴッド", "リキッド・ピープル", "ティラノ・ドレイク"],
    "mana": 1, "keywords": ["right_g_link"], "text": TEXT_1527,
    "abilities": [
        {"kind": "static", "affects": "self",
         "if": {"cmp": [{"link_count": "self"}, ">=", 2]},
         "mod": {"power_when": {"amount": 4000, "when": "attacking"}}},
        {"kind": "trigger",
         "when": {"event": "attack_unblocked",
                  "subject": {"owner": "you", "other": True,
                              "filter": {"races": {"races_of": "self"}}},
                  "target": "player"},
         "effect": [
             {"op": "modify",
              "select": {"ref": "event.subject"},
              "mod": {"breaks_add": 1},
              "duration": "end_of_turn"}]}],
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot607_parse_and_skeleton():
    d = find(PROTO, "T1527")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1527
    parse_card(d, TABLES)


def _attack_and_count_shields(rules, attacker, bz=None):
    """bz（既定は T1527 と attacker）に attacker を置き、
    attacker でプレイヤー攻撃して、相手シールドの残数を返す。"""
    e = setup(rules, {"bz": bz or ["T1527", attacker]}, {})
    assert len(e.zlist("shield", 1)) == 5
    attacked = False
    attack_decisions = 0
    for _ in range(600):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0:
            attack_decisions += 1
            if attacked:
                break
            key = f"attack:{attacker}:player"
            assert key in keys, keys
            e.answer([keys.index(key)])
            attacked = True
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert attacked
    return len(e.zlist("shield", 1))


def test_pilot607_same_race_attacker_breaks_two(rules):
    # ゴッド（種族共有）の攻撃: 1+1=2枚ブレイク
    assert _attack_and_count_shields(rules, "T531") == 3


def test_pilot607_self_attack_no_bonus(rules):
    # T1527 自身の攻撃: 「他の」なのでボーナスなし
    # （2体置くと互いに「他の」となり誘発するため単体で置く）
    assert _attack_and_count_shields(rules, "T1527",
                                     bz=["T1527"]) == 4


def test_pilot607_other_race_no_bonus(rules):
    # 種族を共有しない T001 の攻撃: ボーナスなし
    assert _attack_and_count_shields(rules, "T001") == 4
