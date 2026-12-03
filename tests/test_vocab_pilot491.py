"""語彙パイロット第491弾: ultra_dorongo
（ウルトラ・ドロン・ゴー、pure 2件全件）
— ドリフト（第266弾の確立形）。

gap 名 ultra_dorongo と partial の注記
「ウルトラ・ドロン・ゴーを表す語彙が無い」
は古い記録で、ウルトラ・ドロン・ゴーは
第266弾でそのまま語彙化済みだった:

- 誘発 {event: move, from: bz, subject:
  self}（行き先を問わない「離れた時」）
  ＋ may [move {select: {zone: hand,
  owner: you, filter: {types:
  [exile_creature], name_has: X}},
  count: 1, to: bz, reason: put}]。
- 「自分の他の《X》名エグザイルを出す
  ことはできない」は制限の常在型5件
  （hand / graveyard / mana / deck /
  shield、mod {deny: [enter_bz]}、
  チーム・エグザイルの無視は if の否定。
  第489弾と同形）。
- 残りの条項も確立形: 攻撃時の
  パワー-3000 は modify {mod: {power:
  -3000}, duration: end_of_turn}、
  「無限にパワーを失う」はパワー-∞の
  登録先例に倣い -999999。

対象は pure 2件全件:
- dmr12-026 豚乱舞 ブータン・ジャクソン
  （proto T1342 型、alias dmr12-026m は
  独立行なし）
- dmr12-s03 凶槍乱舞 デスメタル・パンク
  （proto T1343 型、alias 無し）
対象・alias とも real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録
（選定段階で実測）。判別役として
T1344（《乱舞》名エグザイル・バニラ）
を proto に新設。

センサス（rejects 1,793件）: pure
1,647件 / multi 128件 / 空 gaps 18件。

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


def _restriction(name):
    return [{"kind": "static",
             "affects": {"zone": z, "owner": "you",
                         "filter": {"name_has": name,
                                    "types": ["exile_creature"]}},
             "if": {"not": {"exists": {
                 "zone": ["hand", "bz"], "owner": "you",
                 "filter": {"name_has": "チーム・エグザイル"}}}},
             "mod": {"deny": ["enter_bz"]}}
            for z in ("hand", "graveyard", "mana", "deck",
                      "shield")]


def _ultra(name):
    return {"kind": "trigger",
            "when": {"event": "move", "from": "bz",
                     "subject": "self"},
            "effect": [{"op": "may", "body": [
                {"op": "move",
                 "select": {"zone": "hand", "owner": "you",
                            "filter": {"types": ["exile_creature"],
                                       "name_has": name},
                            "count": 1},
                 "to": "bz", "reason": "put"}]}]}


def _atk(power):
    return {"kind": "trigger",
            "when": {"event": "attack", "subject": "self"},
            "effect": [{"op": "modify",
                        "select": {"zone": "bz", "owner": "opp",
                                   "filter": {"types": ["creature"]},
                                   "count": 1},
                        "mod": {"power": power},
                        "duration": "end_of_turn"}]}


TEXT_J = ("このクリーチャーが攻撃する時、バトルゾーンにある"
          "相手のクリーチャーを１体選ぶ。そのターン、その"
          "クリーチャーのパワーは-3000される。（パワー０以下"
          "のクリーチャーは破壊される）ウルトラ・ドロン・"
          "ゴー：このクリーチャーがバトルゾーンを離れた時、"
          "名前に《乱舞》とあるエグザイル・クリーチャーを"
          "１体、自分の手札からバトルゾーンに出してもよい。"
          "自分の他の、名前に《乱舞》とあるエグザイル・"
          "クリーチャーをバトルゾーンに出すことはできない。")
TEXT_D = ("このクリーチャーが攻撃する時、バトルゾーンにある"
          "相手のクリーチャーを１体選ぶ。このターン、その"
          "クリーチャーは無限にパワーを失う。（パワー０以下"
          "のクリーチャーは破壊される）W・ブレイカー"
          "ウルトラ・ドロン・ゴー：このクリーチャーが"
          "バトルゾーンを離れた時、名前に《乱舞》とある"
          "エグザイル・クリーチャーを１体、自分の手札から"
          "バトルゾーンに出してもよい。自分の他の、名前に"
          "《乱舞》とあるエグザイル・クリーチャーを"
          "バトルゾーンに出すことはできない。")

FORM_JACKSON = {
    "id": "dmr12-026", "name": "豚乱舞 ブータン・ジャクソン",
    "types": ["creature", "exile_creature"],
    "civs": ["darkness"],
    "cost": 4, "power": 1000,
    "races": ["アウトレイジMAX"],
    "mana": 1,
    "text": TEXT_J,
    "abilities": [_atk(-3000), _ultra("乱舞")] + _restriction("乱舞")}

FORM_DEATH = {
    "id": "dmr12-s03", "name": "凶槍乱舞 デスメタル・パンク",
    "types": ["creature", "exile_creature"],
    "civs": ["darkness"],
    "cost": 8, "power": 8000,
    "races": ["アウトレイジMAX"],
    "mana": 1,
    "text": TEXT_D,
    "keywords": ["double_breaker"],
    "abilities": [_atk(-999999), _ultra("乱舞")] + _restriction("乱舞")}

FORMS = {"dmr12-026": FORM_JACKSON,
         "dmr12-s03": FORM_DEATH}
PROTO_OF = {"dmr12-026": "T1342",
            "dmr12-s03": "T1343"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


# ---------- parse / validation ----------

def test_pilot491_proto_parse(rules):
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


def test_pilot491_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot491_invalid_forms():
    bad = copy.deepcopy(FORM_JACKSON)
    bad["abilities"][0]["effect"][0]["select"]["zone"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_DEATH)
    bad["abilities"][2]["affects"]["filter"]["bogus_key"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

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
        elif kind == "choose_cards":
            opts = d["options"]
            idx = next((i for i, o in enumerate(opts)
                        if e.s.cards[o["cid"]].defn == "T1342"), None)
            e.answer([idx] if idx is not None
                     else list(range(d.get("min", 0))))
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot491_jackson_attack_minus3000(rules):
    """ジャクソン型: 攻撃する時、相手の
    クリーチャー１体のパワーは-3000される
    （T005 パワー3000 → 0以下で破壊）。"""
    e = _build(rules,
               {"bz": ["T1342"], "deck": ["T001"] * 10},
               {"bz": ["T005"], "deck": ["T001"] * 15})
    _drive(e, atk="T1342",
           stop=lambda e: "T005" in _defns(e, "graveyard", 1))
    assert "T005" in _defns(e, "graveyard", 1)


def test_pilot491_death_attack_minus_infinite(rules):
    """デスメタル型: 攻撃する時、相手の
    クリーチャー１体は無限にパワーを失う
    （T005 パワー3000 → 破壊）。"""
    e = _build(rules,
               {"bz": ["T1343"], "deck": ["T001"] * 10},
               {"bz": ["T005"], "deck": ["T001"] * 15})
    _drive(e, atk="T1343",
           stop=lambda e: "T005" in _defns(e, "graveyard", 1))
    assert "T005" in _defns(e, "graveyard", 1)


def test_pilot491_ultra_dorongo_puts_ranbu_exile(rules):
    """ジャクソン型のウルトラ・ドロン・ゴー:
    破壊されて離れた時、手札の《乱舞》名
    エグザイル T1344 を場に出す。"""
    e = _build(rules,
               {"bz": ["T1342"], "hand": ["T1344"],
                "deck": ["T001"] * 10},
               {"hand": ["T056"], "mana": ["T008"] * 3,
                "deck": ["T001"] * 15})
    _drive(e, play="T056",
           stop=lambda e: "T1344" in _defns(e, "bz", 0))
    assert "T1342" in _defns(e, "graveyard", 0)
    assert "T1344" in _defns(e, "bz", 0)


def test_pilot491_restriction_blocks_ranbu_exile(rules):
    """ジャクソン型の制限: 場にいる間、
    《乱舞》名エグザイル T1344 は召喚
    できず、別名エグザイル T739 と
    非エグザイル T001 は出せる。"""
    e = _build(rules,
               {"bz": ["T1342"], "hand": ["T1344", "T739", "T001"],
                "mana": ["T008"] * 3 + ["T005"] * 5 + ["T001"] * 3,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T1344" not in keys
    assert "play:T739" in keys
    assert "play:T001" in keys
