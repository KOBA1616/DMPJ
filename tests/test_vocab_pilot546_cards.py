"""語彙パイロット第546弾の実カード parse テスト（ラウンド580で登録）。

conditional_require_attack 家族のうち対象指定の遅延付与型1件:
- dmr01-025 催眠鎌カマン・カマーン: 自分または自分の他の闇のハンターが
  出た時、相手クリーチャーを1体選んでもよい。次の相手のターン中、
  そのクリーチャーは可能であれば攻撃する（modify の require [attack]、
  duration until_next_opp_turn_end）。ハンティングはキーワード。
実挙動は full_rules で実カード同士で固定する。
"""
from pathlib import Path

from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_KAMAN = {
    "id": "dmr01-025", "name": "催眠鎌カマン・カマーン",
    "types": ["creature"], "civs": ["darkness"], "cost": 4, "power": 3000,
    "races": ["ダークロード", "ハンター"], "mana": 1,
    "keywords": ["hunting"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "civs": ["darkness"],
                                         "races": ["ハンター"]}}},
         "effect": [
             {"op": "choose",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]},
                         "count": 1, "up_to": True},
              "as": "t"},
             {"op": "modify",
              "select": {"ref": "t", "count": "all"},
              "mod": {"require": ["attack"]},
              "duration": "until_next_opp_turn_end"}]}],
    "text": "このクリーチャーまたは自分の他の闇のハンターをバトルゾーンに出した時、バトルゾーンにある相手のクリーチャーを１体選んでもよい。次の相手のターン中、そのクリーチャーは可能であれば攻撃する。\nハンティング(バトル中、このクリーチャーのパワーは、バトルゾーンにある自分のハンター１体につき+1000される)",
}


def test_kaman_registered_form():
    d = find(CONV, "dmr01-025")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_KAMAN
    assert "aliases" not in d["source"]


def test_kaman_forces_real_opponent_to_attack():
    """実カードのカマン・カマーンが出た時、実カードの相手クリーチャー
    （dm24ex3-tf44）を選び、次の相手のターンに攻撃を強制できる
    （対象は実際に攻撃してタップし、自分のシールドをブレイクする）。"""
    e = setup(full_rules(),
              {"hand": ["dmr01-025"],
               "mana": ["dm10-052", "T001", "T001", "T001"],
               "shield": ["T001"]},
              {"bz": ["dm24ex3-tf44"], "shield": ["T001"] * 3},
              deck_size=40)
    opp = next(c for c in e.zlist("bz", 1))
    shields0 = len(e.zlist("shield", 0))
    chooses = 0
    req_seen = False
    for _ in range(900):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "choose_cards":
            chooses += 1
            hit = next((i for i, o in enumerate(d["options"])
                        if o.get("cid") == opp), None)
            e.answer([hit] if hit is not None else [])
        elif d["kind"] == "main" and e.s.active == 0 \
                and "play:dmr01-025" in keys:
            e.answer([keys.index("play:dmr01-025")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "declare_strigger":
            e.answer([])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if "attack" in e.chars_ro(opp)["require"]:
            req_seen = True
        if chooses >= 1 and e.s.turn >= 4:
            break
    assert chooses >= 1 and req_seen
    assert e.s.cards[opp].tapped or len(e.zlist("shield", 0)) < shields0
