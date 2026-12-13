"""語彙パイロット第577弾の実カード parse テスト（ラウンド611で
stale クリーンアップ）。

destroy_self_after_attacking_player 家族:
- dm02-046 ねじれる者ボーン・スライム は、正本 dmsd16-013 の
  同名別刷りで、正本が converted に登録済み（source.aliases に
  dm02-046 を含む）。rejects 行は stale として reopen で除去した。
- ここでは正本 dmsd16-013 の登録形と、dm02-046 のカバレッジ、
  実カードの挙動を固定する。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.cards.identity import canon_id  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = Path(__file__).resolve().parents[1]
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJ = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"

FORM = {
    "id": "dmsd16-013", "name": "ねじれる者ボーン・スライム",
    "types": ["creature"], "civs": ["darkness"], "cost": 1,
    "power": 1000, "races": ["リビング・デッド"], "mana": 1,
    "keywords": ["blocker"],
    "text": ("ブロッカー（このクリーチャーをタップして、"
             "相手クリーチャーの攻撃先をこのクリーチャーに"
             "変更してもよい）\n"
             "このクリーチャーが相手プレイヤーを攻撃する時、"
             "攻撃の後、破壊する。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack_end", "subject": "self",
                  "target": "player"},
         "effect": [{"op": "move", "select": {"ref": "self"},
                     "to": "graveyard", "reason": "put"}]}],
}


def test_canon_registered_form():
    d = find(CONV, "dmsd16-013")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)


def test_dm02_046_covered_by_canon():
    """dm02-046 は正本の alias としてカバーされ、独立エントリも
    rejects 行も存在しない。"""
    assert canon_id("dm02-046") == "dmsd16-013"
    d = find(CONV, "dmsd16-013")
    assert "dm02-046" in d["source"]["aliases"]
    assert find(CONV, "dm02-046") is None
    ids = {json.loads(l)["id"] for l in REJ.read_text().splitlines()
           if l.strip()}
    assert "dm02-046" not in ids


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def test_canon_destroyed_after_attacking_player():
    """実カード（正本）: プレイヤーを攻撃すると、攻撃の後に
    墓地に置かれる。"""
    rules = full_rules()
    e = setup(rules,
              {"bz": ["dmsd16-013"], "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    charges1 = 0
    for _ in range(600):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge":
            if d["player"] == 1:
                charges1 += 1
                if charges1 == 2:
                    break
            e.answer([keys.index("pass")])
        elif d["kind"] == "main":
            e.answer([keys.index("pass")])
        elif d["kind"] == "attack":
            if (d["player"] == 0
                    and "attack:dmsd16-013:player" in keys):
                e.answer([keys.index("attack:dmsd16-013:player")])
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert _defns(e, "bz", 0) == []
    assert _defns(e, "graveyard", 0) == ["dmsd16-013"]
