"""語彙パイロット第542弾の実カード parse テスト（ラウンド576で登録）。

enter_without_summon_trigger 家族1件:
- dm22rp2x-030 星姫械 デネビア（光のクリーチャー・コスト2・パワー2000。
  相手のクリーチャーが召喚以外の方法で手札から出た時、そのコスト以下の
  光クリーチャー/光タマシードを手札から出してもよい。別刷り dm22rp2-030 が
  source.aliases に自動付与）
"""
from pathlib import Path

from tests._conv_cache import find  # noqa: E402

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_DENEBIA = {
    "id": "dm22rp2x-030", "name": "星姫械 デネビア",
    "types": ["creature"], "civs": ["light"], "cost": 2, "power": 2000,
    "races": ["メカ・デル・ステラ"], "mana": 1,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "from": "hand", "to": "bz",
                  "not_reason": "summon",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"]}}},
         "effect": [
             {"op": "may",
              "body": [
                  {"op": "move",
                   "select": {"zone": "hand", "owner": "you",
                              "filter": {"civs": ["light"],
                                         "any_of": [{"types": ["creature"]},
                                                    {"types": ["tamaseed"]}],
                                         "cost_le": {"cost_of":
                                                     {"ref": "event.subject"}}},
                              "count": 1},
                   "to": "bz", "reason": "put"}]}]}],
    "text": ("相手のクリーチャーが召喚以外の方法で持ち主の手札から"
             "出た時、そのクリーチャーのコスト以下の、光のクリーチャー"
             "１体または光のタマシードを１枚、自分の手札から出してもよい。"),
}


def test_denebia_registered_form():
    d = find(CONV, "dm22rp2x-030")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_DENEBIA
    assert d["source"]["aliases"] == ["dm22rp2-030"]
