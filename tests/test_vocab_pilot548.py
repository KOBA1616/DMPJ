"""語彙パイロット第548弾: 手札ゾーンのターン終了時誘発（ジョーカーズ合計
コスト7以上バウンス→このクリーチャーを出す）＋離脱時 use_cip 再利用。

- T1451 富士山ッピング型: 手札にある間、自分のターンの終わりに発動する
  誘発（zone: hand）。合計コストの事前判定（total_cost 式）→ may →
  total_cost_ge 選択で自分のジョーカーズを手札に戻し、このクリーチャーを
  出す。加えてジャストダイバー、CIP の山札上3枚公開、他のジョーカーズが
  離れた時の use_cip（once_per_turn）。
- T1452 ジョーカーズCIP役（ドロー）: バウンス素材兼 use_cip の対象。
- T1453 ジョーカーズ通常役: バウンス素材（コスト3。4＋3＝7）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim import load_rules  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import answer  # noqa: E402

TABLES = load_tables()

A1 = {"kind": "trigger", "zone": "hand",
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
                    "to": "bz", "reason": "put"}]}]}]}
A2 = {"kind": "trigger",
      "when": {"event": "move", "to": "bz", "subject": "self"},
      "effect": [{"op": "modify", "select": {"ref": "self"},
                  "mod": {"deny": ["be_chosen", "be_attacked"]},
                  "duration": "until_next_own_turn_start"}]}
A3 = {"kind": "trigger",
      "when": {"event": "move", "to": "bz", "subject": "self"},
      "effect": [
          {"op": "choose",
           "select": {"zone": "deck", "owner": "you", "from_top": 3,
                      "look": True, "count": "all"},
           "as": "pile"},
          {"op": "move",
           "select": {"ref": "pile", "filter": {"race_has": "ジョーカーズ"},
                      "count": "any"},
           "to": "hand", "reason": "draw"},
          {"op": "move", "select": {"ref": "pile", "count": "all"},
           "to": "deck", "reason": "put", "position": "bottom"}]}
A4 = {"kind": "trigger", "once_per_turn": True,
      "when": {"event": "move", "from": "bz",
               "subject": {"owner": "you", "other": True,
                           "filter": {"race_has": "ジョーカーズ"}}},
      "effect": [{"op": "use_cip", "select": {"ref": "event.subject"},
                  "optional": True}]}

FORM_1451 = {
    "id": "T1451", "name": "T1451 富士山ッピング型",
    "types": ["creature"], "civs": ["water"], "cost": 5, "power": 6000,
    "races": ["ジョーカーズ"], "mana": 1,
    "keywords": ["blocker", "double_breaker"],
    "abilities": [A1, A2, A3, A4],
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
FORM_1452 = {
    "id": "T1452", "name": "T1452 ジョーカーズCIP役",
    "types": ["creature"], "civs": ["water"], "cost": 4, "power": 1000,
    "races": ["ジョーカーズ"], "mana": 1,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "draw", "count": 1}]}],
    "text": "このクリーチャーが出た時、カードを1枚引く。",
}
FORM_1453 = {
    "id": "T1453", "name": "T1453 ジョーカーズ通常役",
    "types": ["creature"], "civs": ["water"], "cost": 3, "power": 3000,
    "races": ["ジョーカーズ"], "mana": 1,
    "text": "ジョーカーズの通常役（バウンスの合計コスト役）。",
}


def _skeleton(d, form):
    return {k: v for k, v in d.items() if k != "source"} == form


def test_pilot548_parse_and_skeleton():
    for cid, form in (("T1451", FORM_1451), ("T1452", FORM_1452),
                      ("T1453", FORM_1453)):
        d = find(PROTO, cid)
        assert _skeleton(d, form), cid
        parse_card(d, TABLES)


def _by_defn(e, defn, zone=None):
    return [c for c in e.s.cards
            if c.defn == defn and (zone is None or c.zone == zone)]


def _drive_to_opp_charge(e, plan, limit=400):
    """p1 の charge 決定まで進める。plan は kind 別の回答方針。"""
    seen = []
    for _ in range(limit):
        d = e.advance()
        if d is None:
            break
        if d["kind"] == "charge" and d["player"] == 1:
            break
        seen.append(d["kind"])
        keys = [o["key"] for o in d["options"]]
        fn = plan.get(d["kind"])
        if fn is not None:
            fn(e, d)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return seen


def test_pilot548_turn_end_bounce_and_enter():
    """手札の T1451: ターン終わりに合計7（4＋3）を戻して自身が出る。"""
    rules = load_rules()
    e = scenario.build(rules, {
        "p0": {"hand": ["T1451"], "bz": ["T1452", "T1453"]},
        "p1": {"shield": ["T001"] * 5}, "seed": 548})
    fuji = _by_defn(e, "T1451")[0]
    j1 = _by_defn(e, "T1452")[0]
    j2 = _by_defn(e, "T1453")[0]
    state = {"may": 0}

    def on_yes_no(eng, d):
        state["may"] += 1
        keys = [o["key"] for o in d["options"]]
        eng.answer([keys.index("yes")])

    def on_choose(eng, d):
        idx = [i for i, o in enumerate(d["options"])
               if o.get("cid") == j1.cid]
        if idx:
            eng.answer(idx[:1])
        else:
            eng.answer([])

    _drive_to_opp_charge(e, {"yes_no": on_yes_no,
                             "choose_cards": on_choose})
    assert state["may"] == 1                       # may の諮問が1度だけ出た
    assert fuji.zone == "bz"                       # 自身がバトルゾーンへ
    assert j1.zone == "hand" and j2.zone == "hand"  # 合計7の2体が手札へ


def test_pilot548_turn_end_total_below_seven():
    """合計コスト7未満では誘発しても may 自体が出ない（事前判定）。"""
    rules = load_rules()
    e = scenario.build(rules, {
        "p0": {"hand": ["T1451"], "bz": ["T1453"]},
        "p1": {"shield": ["T001"] * 5}, "seed": 549})
    fuji = _by_defn(e, "T1451")[0]
    j2 = _by_defn(e, "T1453")[0]
    state = {"may": 0}

    def on_yes_no(eng, d):
        state["may"] += 1
        keys = [o["key"] for o in d["options"]]
        eng.answer([keys.index("yes")])

    _drive_to_opp_charge(e, {"yes_no": on_yes_no})
    assert state["may"] == 0
    assert fuji.zone == "hand" and j2.zone == "bz"


def test_pilot548_cip_look_top3():
    """通常召喚の CIP: 山札の上3枚からジョーカーズを手札へ、残りは下へ。"""
    rules = load_rules()
    e = scenario.build(rules, {
        "p0": {"hand": ["T1451"], "mana": ["T1453"] * 5,
               "deck": ["T1452", "T001", "T1453"] + ["T001"] * 10,
               "shield": ["T001"]},
        "p1": {"shield": ["T001"] * 5}, "seed": 550})
    z = e.s.zones["deck"][0]          # 山札の上3枚を固定する（上＝先頭）
    by = {}
    for c in z:
        by.setdefault(e.s.cards[c].defn, []).append(c)
    top = [by["T1452"][0], by["T001"][0], by["T1453"][0]]
    e.s.zones["deck"][0][:] = top + [c for c in z if c not in top]
    fuji = _by_defn(e, "T1451")[0]
    filler_top = top[1]
    picked = []
    for _ in range(200):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and "play:T1451" in keys:
            e.answer([keys.index("play:T1451")])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards":
            want = [i for i, o in enumerate(d["options"])
                    if e.s.cards[o["cid"]].defn in ("T1452", "T1453")]
            picked.append(len(want))
            e.answer(want)
            for _ in range(30):                     # 移動の解決まで進める
                d2 = e.advance()
                if d2 is None or d2["kind"] in ("main", "charge", "attack"):
                    break
                k2 = [o["key"] for o in d2["options"]]
                if "pass" in k2:
                    e.answer([k2.index("pass")])
                else:
                    e.answer(list(range(d2["min"])))
            break
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert picked == [2]                            # ジョーカーズ2枚が候補
    assert fuji.zone == "bz"
    assert _by_defn(e, "T1452")[0].zone == "hand"
    assert [c for c in _by_defn(e, "T1453")
            if c.zone == "hand"], "T1453 が手札に加わる"
    assert e.s.zones["deck"][0][-1] == filler_top   # 残りは山札の一番下


def test_pilot548_leave_use_cip():
    """他のジョーカーズが離れた時、その CIP を1つ使える（use_cip）。"""
    rules = load_rules()
    e = scenario.build(rules, {
        "p0": {"bz": ["T1451", "T1452"]},
        "p1": {"bz": ["T004"], "shield": ["T001"] * 5}, "seed": 551})
    cip_card = _by_defn(e, "T1452")[0]
    hand0 = len(e.zlist("hand", 0))
    answer(e, "attack", "attack:T1452:player")
    d = e.advance()                    # ブロック宣言: ブロッカーのカード選択
    assert d is not None and d["kind"] == "block", d
    idx = [i for i, o in enumerate(d["options"])
           if o.get("cid") is not None
           and e.s.cards[o["cid"]].defn == "T004"]
    assert idx, [o["key"] for o in d["options"]]
    e.answer(idx[:1])                  # パワー負けで T1452 が破壊され離れる
    used = 0
    for _ in range(120):
        if len(e.zlist("hand", 0)) == hand0 + 1:
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "use_cip":
            used += 1
            idx = [i for i, k in enumerate(keys) if k.startswith("cip:")]
            assert idx, keys
            e.answer(idx[:1])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert used == 1                                # use_cip の諮問は1度だけ
    assert cip_card.zone == "graveyard"             # 本体は墓地へ
    assert len(e.zlist("hand", 0)) == hand0 + 1     # 離れた側の CIP で1ドロー
