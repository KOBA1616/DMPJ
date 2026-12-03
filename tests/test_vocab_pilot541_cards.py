"""語彙パイロット第541弾の実カード parse テスト（ラウンド575で登録）。

cannot_lose_game_grant 家族1件:
- dm23bd4-016 リュウセイ・天下五剣カイザー（火/自然・コスト8・
  パワー14000。スピードアタッカー＋T・ブレイカー、マッハファイターは
  パターン展開形の出た時誘発、バトルに勝った時に op no_lose で
  次の自分のターンのはじめまで敗北防止）
"""
from pathlib import Path

from tests._conv_cache import find  # noqa: E402

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_KAISER = {
    "id": "dm23bd4-016", "name": "リュウセイ・天下五剣カイザー",
    "types": ["creature"], "civs": ["fire", "nature"], "cost": 8,
    "power": 14000,
    "races": ["レッド・コマンド・ドラゴン", "ハンター"],
    "mana": 1,
    "keywords": ["speed_attacker", "triple_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "modify", "select": {"ref": "self"},
                     "mod": {"allow": [{"action": "attack_creature",
                                        "other": {"tapped": False}}]},
                     "duration": "end_of_turn"}]},
        {"kind": "trigger",
         "when": {"event": "battle_win", "subject": "self"},
         "effect": [{"op": "no_lose", "player": "you",
                     "duration": "until_next_own_turn_start"}]},
    ],
    "text": ("スピードアタッカー\nマッハファイター\nT・ブレイカー\n"
             "このクリーチャーがバトルに勝った時、次の自分のターン"
             "のはじめまで、自分はゲームに負けない。"),
}


def test_kaiser_registered_form():
    d = find(CONV, "dm23bd4-016")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_KAISER
    assert d["source"]["aliases"] == ["dmbd09-004", "dmex09-s03"]
