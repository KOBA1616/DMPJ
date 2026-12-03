"""語彙パイロット第493弾: first_turn_attack_trigger
（このクリーチャーが出たターンに攻撃する時、
pure 2件全件）— ドリフト（entered_this_turn
フィルタ＋確立形の束）。

gap 名 first_turn_attack_trigger と partial の
注記「出たターンの攻撃を照合する語彙が無い」は
古い記録で、部品はすべて確立済みだった:

- 「出たターンに攻撃する時」は攻撃誘発の
  if {exists: {ref: self, filter:
  {entered_this_turn: true}}}（第134弾の
  フィルタ、dm25rp3-021 轟速 ジャ・ヴェルデ
  の先例）。
- 「相手は自身の手札をすべて捨てる」は
  choose {zone: hand, owner: opp, count: all,
  as: h}＋move {ref: h, count: all,
  to: graveyard, reason: discard} の確立形。
- 「このクリーチャーの攻撃中、相手は
  クリーチャーを出せない」は攻撃誘発の
  modify {select: {zone: hand, owner: opp,
  count: all, filter: {types: [creature]}}, mod:
  {deny: [enter_bz]}, duration:
  during_attack}（dmex13-064 暴突の虹幻の
  呪文版と同形）。
- 「相手のクリーチャーは自分を攻撃できない」
  は常在型 affects {owner: opp, zone: bz,
  filter: {types: [creature]}} の
  mod {deny: [attack_player]}
  （dm24rp2-047 の先例）。

対象は pure 2件全件（同名の別刷り2件で、
dm26rp3-sec011 は dm26rp3-s010 の alias）:
- dm26rp3-s010 祝え！冥帝王 ダイジュ・
  ディダノス（proto T1347 型、alias
  dm26rp3-sec011 は独立した rejects 行あり）
対象・alias とも real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録
（選定段階で実測）。

センサス（rejects 1,789件）: pure
1,643件 / multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の
作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

TEXT_D = ("{GS} G・ストライク\nEXライフ\nスピードアタッカー\n"
          "ワールド・ブレイカー\n"
          "このクリーチャーが出たターンに攻撃する時、相手は"
          "自身の手札をすべて捨てる。\n"
          "このクリーチャーの攻撃中、相手はクリーチャーを"
          "出せない。\n"
          "相手のクリーチャーは自分を攻撃できない。")

FORM_DAIJU = {
    "id": "dm26rp3-s010",
    "name": "祝え！冥帝王 ダイジュ・ディダノス",
    "types": ["creature"],
    "civs": ["darkness", "fire", "nature"],
    "cost": 12, "power": 50000,
    "races": ["ディスペクター", "ジャイアント・ドラゴン",
              "フェニックス", "不死樹王国", "美孔麗王国"],
    "mana": 1,
    "text": TEXT_D,
    "keywords": ["g_strike", "ex_life", "speed_attacker",
                 "world_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "if": {"exists": {"ref": "self",
                           "filter": {"entered_this_turn": True}}},
         "effect": [
             {"op": "choose",
              "select": {"zone": "hand", "owner": "opp",
                         "count": "all"},
              "as": "h"},
             {"op": "move",
              "select": {"ref": "h", "count": "all"},
              "to": "graveyard", "reason": "discard"}]},
        {"kind": "trigger",
         "when": {"event": "attack", "subject": "self"},
         "effect": [
             {"op": "modify",
              "select": {"zone": "hand", "owner": "opp",
                         "count": "all",
                         "filter": {"types": ["creature"]}},
              "mod": {"deny": ["enter_bz"]},
              "duration": "during_attack"}]},
        {"kind": "static",
         "affects": {"owner": "opp", "zone": "bz",
                     "filter": {"types": ["creature"]}},
         "mod": {"deny": ["attack_player"]}}]}

FORMS = {"dm26rp3-s010": FORM_DAIJU}
PROTO_OF = {"dm26rp3-s010": "T1347"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _drive(e, play=None, atk=None, stop=None, limit=1200):
    played = False
    attacked = False
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            return
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if play and not played and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            played = True
        elif atk and not attacked and kind == "attack" \
                and d.get("player") == 0:
            ak = [k for k in keys if k.startswith(f"attack:{atk}:")]
            pref = [k for k in ak if k.endswith(":player")] or ak
            if pref:
                e.answer([keys.index(pref[0])])
                attacked = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            return
    raise AssertionError("limit reached")


# ---------- parse / validation ----------

def test_pilot493_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords",
                  "abilities"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot493_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot493_invalid_forms():
    bad = copy.deepcopy(FORM_DAIJU)
    bad["abilities"][0]["if"]["exists"]["filter"]["bogus"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DAIJU)
    bad["abilities"][1]["effect"][0]["select"]["zone"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot493_entered_turn_attack_discards(rules):
    """ダイジュ型: 出たターンに攻撃すると、
    相手は手札をすべて捨てる。攻撃中は相手の
    手札のクリーチャーは enter_bz 不可。"""
    e = _build(rules,
               {"hand": ["T1347"],
                "mana": ["T008", "T005", "T001"] + ["T005"] * 9,
                "deck": ["T001"] * 10},
               {"hand": ["T001", "T002", "T003"],
                "deck": ["T001"] * 15})
    def stop(e):
        return len(e.zlist("graveyard", 1)) >= 3

    _drive(e, play="T1347", atk="T1347", stop=stop)
    gy = sorted(e.s.cards[c].defn for c in e.zlist("graveyard", 1))
    assert gy == ["T001", "T002", "T003"]  # 元の手札3枚すべて
    hand1 = [e.s.cards[c].defn for c in e.zlist("hand", 1)]
    assert "T002" not in hand1 and "T003" not in hand1


def test_pilot493_during_attack_opp_cannot_enter(rules):
    """ダイジュ型: 出たターンでない攻撃でも、
    攻撃中は相手は手札からクリーチャーを
    出せない（permits の enter_bz が攻撃中
    だけ落ちる）。出たターンの誘発は
    発火しないので相手の手札は残る。"""
    e = _build(rules,
               {"bz": ["T1347"], "deck": ["T001"] * 10},
               {"hand": ["T001"], "bz": ["T004"],
                "deck": ["T001"] * 15})
    own_phases = 0
    probes = []
    attacking = False
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if attacking:
            if kind in ("charge", "main", "attack"):
                break  # 攻撃の解決が終わった
            hand1 = e.zlist("hand", 1)
            assert hand1  # 捨てられていない
            probes.append(e.permits(hand1[0], "enter_bz"))
        if kind == "attack" and d.get("player") == 0:
            own_phases += 1
            if own_phases >= 2:
                ak = [k for k in keys
                      if k.startswith("attack:T1347:")]
                pref = [k for k in ak if k.endswith(":player")] or ak
                e.answer([keys.index(pref[0])])
                attacking = True
                continue
            e.answer([keys.index("pass")])
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert probes and not all(probes), probes
    # 攻撃が終われば制限は解ける
    for _ in range(200):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d.get("player") == 0:
            break
        if "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
    hand1 = e.zlist("hand", 1)
    if hand1:
        assert e.permits(hand1[0], "enter_bz")


def test_pilot493_opp_cannot_attack_player(rules):
    """ダイジュ型: 場にある間、相手の
    クリーチャーは自分を攻撃できない
    （permits の attack_player が落ちる）。
    自分のクリーチャーは影響を受けない。"""
    e = _build(rules,
               {"bz": ["T1347"], "deck": ["T001"] * 10},
               {"bz": ["T001"], "deck": ["T001"] * 15})
    opp = e.bz_tops(1)[0]
    assert not e.permits(opp, "attack_player")
    mine = e.bz_tops(0)[0]
    assert e.permits(mine, "attack_player")
