"""語彙パイロット第561弾の実カード parse テスト（ラウンド595で登録）。

deck_top_return 家族:
- dmrp02-029 テキサス・ストーム: 「自分の進化ではないクリーチャーを
  １体、表向きのまま山札の上に置く。その後、それを山札の上から
  バトルゾーンに戻す。そのクリーチャーは、相手のシールドを１つ
  ブレイクする」（move position: top ＋ ref 復帰 ＋ op break）。
実挙動は proto の踏み台役（T1475 CIP役・T001・T017）で固定する。
復帰したクリーチャーは新規参入として CIP が再誘発し召喚酔いする。
"""
import os
from collections import Counter
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_029 = {
    "id": "dmrp02-029", "name": "テキサス・ストーム",
    "types": ["spell"], "civs": ["zero"], "cost": 5,
    "races": ["ジョーカーズ"], "mana": 1,
    "spell": [
        {"op": "move",
         "select": {"zone": "bz", "owner": "you",
                    "filter": {"types": ["creature"],
                               "not_types": ["evolution"]},
                    "count": 1},
         "to": "deck", "reason": "put", "position": "top",
         "face_up": True, "as": "moved"},
        {"op": "if", "cond": {"cmp": [{"var": "moved"}, ">", 0]},
         "then": [
             {"op": "move", "select": {"ref": "moved"},
              "to": "bz", "reason": "put"},
             {"op": "break", "player": "opp", "count": 1}]}],
    "text": ("自分の進化ではないクリーチャーを１体、表向きのまま"
             "山札の上に置く。その後、それを山札の上からバトルゾーンに"
             "戻す。そのクリーチャーは、相手のシールドを１つブレイクする。"),
}


def test_029_parse_and_skeleton():
    d = find(CONV, "dmrp02-029")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_029
    parse_card(d, TABLES)


def test_029_round_trip_and_break():
    """実カード: 非進化を退避→復帰させると CIP が再誘発し盾が割れる。"""
    rules = full_rules()
    e = scenario.build(rules, {
        "p0": {"bz": ["T1475", "T001", "T017"],
               "hand": ["dmrp02-029"],
               "mana": ["dmrp02-029"] * 5,
               "shield": ["T001"] * 5},
        "p1": {"shield": ["T001"] * 5},
        "seed": 595})
    cast = False
    move_cands = None
    attack_keys = None
    for _ in range(200):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if cast and d["kind"] == "attack" and d["player"] == 0:
            attack_keys = keys
            break
        if not cast and d["kind"] == "main" \
                and "play:dmrp02-029" in keys:
            e.answer([keys.index("play:dmrp02-029")])
            cast = True
        elif d["kind"] == "choose_shields":
            e.answer([0])
        elif d["kind"] == "choose_cards":
            bz = [i for i, o in enumerate(d["options"])
                  if o.get("cid") is not None
                  and e.s.cards[o["cid"]].zone == "bz"]
            if bz:
                move_cands = sorted(
                    e.s.cards[d["options"][i]["cid"]].defn for i in bz)
                pick = next(i for i in bz
                            if e.s.cards[d["options"][i]["cid"]].defn
                            == "T1475")
                e.answer([pick])
            else:
                e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert cast
    assert move_cands == ["T001", "T1475"]   # 進化 T017 は候補外
    assert len(e.zlist("shield", 1)) == 4
    assert len(e.zlist("hand", 1)) == 1
    assert len(e.zlist("hand", 0)) == 1       # 復帰時 CIP のドロー
    assert len(e.zlist("deck", 0)) == 19
    tops = Counter(e.s.cards[c].defn for c in e.zlist("bz", 0))
    assert tops["T1475"] == 1 and tops["T001"] == 1 \
        and tops["T017"] == 1
    assert not any(k.startswith("attack:T1475") for k in attack_keys)
    assert any(k.startswith("attack:T001") for k in attack_keys)
