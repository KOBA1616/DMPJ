"""語彙パイロット第544弾の実カード parse テスト（ラウンド578で登録）。

mana_enters_untapped 家族1件:
- dm25-028 幻獣妖精ユキゴン（多色カードをタップして自分のマナゾーンに
  置く時、かわりにアンタップして置く置換。move op の untapped フラグ使用）
実挙動は full_rules で実カード同士（ユキゴン在場で実在の多色カード
dm26ex3-dcr013 龍仙ロマネスクをチャージする）で固定する。
"""
from pathlib import Path

from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_YUKIGON = {
    "id": "dm25-028", "name": "幻獣妖精ユキゴン",
    "types": ["creature"], "civs": ["nature"], "cost": 3, "power": 2000,
    "races": ["スノーフェアリー", "ドリームメイト"], "mana": 1,
    "abilities": [
        {"kind": "replace",
         "when": {"event": "move", "to": "mana",
                  "subject": {"owner": "you",
                              "filter": {"multicolor": True}}},
         "instead": [
             {"op": "move", "select": {"ref": "event.subject"},
              "to": "mana", "reason": "charge", "untapped": True}]}],
    "text": "多色カードをタップして自分のマナゾーンに置く時、かわりにアンタップして置く。",
}


def test_yukigon_registered_form():
    d = find(CONV, "dm25-028")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_YUKIGON
    assert "aliases" not in d["source"]


def test_real_multicolor_charge_enters_untapped():
    """実カードのユキゴンがいる時、実在の多色カード
    （dm26ex3-dcr013 龍仙ロマネスク）のチャージはアンタップで置かれる。"""
    e = setup(full_rules(),
              {"bz": ["dm25-028"], "hand": ["dm26ex3-dcr013"]}, {"bz": []})
    charged = False
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and not charged:
            hit = next((i for i, o in enumerate(d["options"])
                        if o.get("cid") is not None
                        and e.s.cards[o["cid"]].defn == "dm26ex3-dcr013"),
                       None)
            if hit is not None:
                e.answer([hit])
                charged = True
                e.advance()   # 移動と置換の解決を確定させる
                break
            e.answer([keys.index("pass")])
            continue
        if d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert charged
    c = next(e.s.cards[c] for c in e.zlist("mana", 0)
             if e.s.cards[c].defn == "dm26ex3-dcr013")
    assert c.tapped is False
