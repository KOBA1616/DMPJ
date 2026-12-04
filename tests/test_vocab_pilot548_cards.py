"""語彙パイロット第548弾の実カード parse テスト（ラウンド582で登録）。

end_of_turn_bounce_total_cost_play_self 家族:
- dm26rp3-s003 Dr.富士山ッピング: 手札ゾーンのターン終了時誘発で
  ジョーカーズ合計コスト7以上を手札に戻して自身を出す＋ジャストダイバー
  ＋CIP の山札上3枚公開＋他のジョーカーズ離脱時の use_cip
  （alias: dm26rp3-sec004）
登録形は partial 既存能力（ジャストダイバー）が先頭に来る順序。
実挙動は proto の素材役（T1452/T1453）と組み合わせて固定する。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402

TABLES = load_tables()
CONV = Path(__file__).resolve().parents[1] / "data" / "cards" / "converted.yaml"

FORM_S003 = {
    "id": "dm26rp3-s003", "name": "Dr.富士山ッピング(DM26RP3 S3/S11)",
    "types": ["creature"], "civs": ["water"], "cost": 5, "power": 6000,
    "races": ["ジョーカーズ"], "mana": 1,
    "keywords": ["blocker", "double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "modify", "select": {"ref": "self"},
                     "mod": {"deny": ["be_chosen", "be_attacked"]},
                     "duration": "until_next_own_turn_start"}]},
        {"kind": "trigger", "zone": "hand",
         "when": {"event": "turn_end", "player": "you"},
         "effect": [
             {"op": "if",
              "cond": {"cmp": [{"total_cost": {
                  "zone": "bz", "owner": "you",
                  "filter": {"types": ["creature"],
                             "race_has": "ジョーカーズ"}}}, ">=", 7]},
              "then": [
                  {"op": "may", "body": [
                      {"op": "move",
                       "select": {"zone": "bz", "owner": "you",
                                  "filter": {"types": ["creature"],
                                             "race_has": "ジョーカーズ"},
                                  "total_cost_ge": 7},
                       "to": "hand", "reason": "return"},
                      {"op": "move", "select": {"ref": "self"},
                       "to": "bz", "reason": "put"}]}]}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you", "from_top": 3,
                         "look": True, "count": "all"},
              "as": "pile"},
             {"op": "move",
              "select": {"ref": "pile",
                         "filter": {"race_has": "ジョーカーズ"},
                         "count": "any"},
              "to": "hand", "reason": "draw"},
             {"op": "move", "select": {"ref": "pile", "count": "all"},
              "to": "deck", "reason": "put", "position": "bottom"}]},
        {"kind": "trigger", "once_per_turn": True,
         "when": {"event": "move", "from": "bz",
                  "subject": {"owner": "you", "other": True,
                              "filter": {"race_has": "ジョーカーズ"}}},
         "effect": [{"op": "use_cip", "select": {"ref": "event.subject"},
                     "optional": True}]}],
    "text": "自分のターンの終わりに、このクリーチャーが自分の手札にあれば、"
            "自分のジョーカーズ・クリーチャーをコストの合計が７以上になる"
            "ように好きな数手札に戻してもよい。そうしたら、このクリーチャー"
            "を出す。\nブロッカー　ジャストダイバー　W・ブレイカー\n"
            "このクリーチャーが出た時、自分の山札の上から３枚を表向きに"
            "する。その中からジョーカーズ・カードを好きな枚数手札に加え、"
            "残りを好きな順序で山札の下に置く。\n各ターンに１度、自分の"
            "他のジョーカーズが離れた時、それの出た時にトリガーする能力を"
            "１つ使ってもよい。",
}


def test_s003_parse_and_skeleton():
    d = find(CONV, "dm26rp3-s003")
    assert d is not None
    assert d["source"].get("aliases") == ["dm26rp3-sec004"]
    assert {k: v for k, v in d.items() if k != "source"} == FORM_S003
    parse_card(d, TABLES)


def test_s003_turn_end_bounce_and_enter():
    """実カード: 手札から、合計7（proto 素材4＋3）を戻して自身が出る。"""
    rules = full_rules()
    e = scenario.build(rules, {
        "p0": {"hand": ["dm26rp3-s003"], "bz": ["T1452", "T1453"]},
        "p1": {"shield": ["T001"] * 5}, "seed": 582})
    fuji = next(c for c in e.s.cards if c.defn == "dm26rp3-s003")
    j1 = next(c for c in e.s.cards if c.defn == "T1452")
    may = 0
    for _ in range(400):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "charge" and d["player"] == 1:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no":
            may += 1
            e.answer([keys.index("yes")])
        elif d["kind"] == "choose_cards":
            idx = [i for i, o in enumerate(d["options"])
                   if o.get("cid") == j1.cid]
            e.answer(idx[:1] if idx else [])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert may == 1
    assert fuji.zone == "bz"
    assert all(c.zone == "hand" for c in e.s.cards
               if c.defn in ("T1452", "T1453"))
