# -*- coding: utf-8 -*-
"""第725弾: cancel_attack（その攻撃を中止する）

対象: T1707 シャダン型（ゼロ、コスト6、ジョーカーズ）、
T1708 メイ型（自然、コスト1、ドリームメイト/ハンター）、
T1709 紋章型（光/水、呪文コスト3）。
実カードは dm24ex3-tf18 シャダンＱ（alias 3件）、
dm24ex1-024 お目覚めメイ様（alias 3件）、dmr22-024 賢者の紋章。

形: 新語彙なし。op cancel_attack は現行エンジンに存在し、
イディオムは確立済み:
- 自分をタップして相手の攻撃を中止: dmsd01-010 バッテン親父
  （ラウンド285）と同一文・同一形。trigger
  {when: {event: attack, subject: {owner: opp}}} →
  may [if {exists: {ref: self, filter: {tapped: false}}}
  then [tap self, cancel_attack]]。
- G・ゼロは free_if {exists: {zone: bz, owner: you,
  filter: {races: [ジョーカーズ], cost_ge: 5}}}。
- ブロックされなかった時の勝ち/中止: attack_unblocked
  イベント（第229弾バイオ・K のイディオム。ブレイク前に
  発火するため、その時点の中止でブレイクを止められる）に
  if {cmp: [count ドリームメイト, ">=", 7]} then [win]
  else [cancel_attack]。

T1707 の実挙動: (1) コスト5以上のジョーカーズがいれば
無料召喚の選択肢（play:T1707:free）が出て、いなければ
出ない。(2) 相手の攻撃時にタップして中止すると、
シールドは減らない。
T1708 の実挙動: (3) ドリームメイト7体で攻撃が通ると
ゲームに勝つ。(4) 7体未満では攻撃が中止され、相手の
シールドは減らない。
T1709 の実挙動: (5) 革命０トリガー（declare + play_free、
partial 構築済みの形）で唱え、山札上3枚に光の
クリーチャーがあれば攻撃は中止され（シールド0でも
負けない）、action_limit {player: opp, attack: 0,
until: opp_next_turn} でそのターンの後続攻撃も止まる。
次の相手ターンには制限が切れる。(6) 山札上がすべて
闇のクリーチャーなら条件不成立で攻撃は通る。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

_CANCEL_TRIGGER = {
    "kind": "trigger",
    "when": {"event": "attack", "subject": {"owner": "opp"}},
    "effect": [
        {"op": "may",
         "body": [
             {"op": "if",
              "cond": {"exists": {"ref": "self",
                                  "filter": {"tapped": False}}},
              "then": [
                  {"op": "tap", "select": {"ref": "self"}},
                  {"op": "cancel_attack"},
              ]},
         ]},
    ],
}

FORM_T1707 = {
    "id": "T1707", "name": "シャダン型",
    "types": ["creature"], "civs": ["zero"],
    "cost": 6, "power": 3000, "races": ["ジョーカーズ"], "mana": 1,
    "free_if": {"exists": {"zone": "bz", "owner": "you",
                           "filter": {"races": ["ジョーカーズ"],
                                      "cost_ge": 5}}},
    "text": ("G・ゼロ：自分のコスト５以上のジョーカーズがあれば、"
             "このクリーチャーをコストを支払わずに召喚してもよい。"
             "クリーチャーが自分を攻撃する時、このクリーチャーを"
             "タップしてその攻撃を中止してもよい。"),
    "abilities": [_CANCEL_TRIGGER],
}

FORM_T1708 = {
    "id": "T1708", "name": "メイ型",
    "types": ["creature"], "civs": ["nature"],
    "cost": 1, "power": 1000, "races": ["ドリームメイト", "ハンター"],
    "mana": 1,
    "text": ("このクリーチャーが相手プレイヤーを攻撃してブロック"
             "されなかった時、自分のドリームメイト・クリーチャーが"
             "７体以上あれば、自分はゲームに勝つ。そうでなければ、"
             "その攻撃を中止する。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "attack_unblocked", "subject": "self",
                  "target": "player"},
         "effect": [
             {"op": "if",
              "cond": {"cmp": [
                  {"count": {"zone": "bz", "owner": "you",
                             "filter": {"races": ["ドリームメイト"]}}},
                  ">=", 7]},
              "then": [{"op": "win"}],
              "else": [{"op": "cancel_attack"}]},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot725_parse():
    for form in (FORM_T1707, FORM_T1708):
        d = find(PROTO, form["id"])
        assert {k: v for k, v in d.items() if k != "source"} == form
        parse_card(d, TABLES)


def test_pilot725_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    import pathlib
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_T1707, FORM_T1708):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot725_invalid_forms():
    bad = copy.deepcopy(FORM_T1707)
    bad["abilities"][0]["effect"][0]["body"][0]["then"][1]["op"] = "bogus_op"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_T1708)
    bad["abilities"][0]["when"]["event"] = "attack_bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _drive(e, on_attack=None, on_yes_no=None, limit=300, stop_turn=None):
    """汎用ドライバ。on_attack(player, keys) がキーを返したら
    それを選ぶ。on_yes_no が True なら yes を選ぶ。
    stop_turn に達したら止める（中止の観測はターン内で行う:
    タップは次の自分のターン開始で解けてしまうため）。"""
    for _ in range(limit):
        if stop_turn is not None and e.s.turn >= stop_turn:
            return
        d = e.advance()
        if d is None or e.s.result is not None:
            return
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and on_attack is not None:
            pick = on_attack(d.get("player"), keys)
            if pick is not None:
                e.answer([keys.index(pick)])
                continue
        if kind == "yes_no":
            e.answer([keys.index("yes" if on_yes_no else "no")])
        elif kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def test_pilot725_g_zero_free_option(rules):
    """コスト5以上のジョーカーズ（T1707 自身）がいれば
    無料召喚の選択肢が出て、いなければ出ない。"""
    e = setup(rules, {"bz": ["T1707"], "hand": ["T1707"]}, {},
              filler="T001", deck_size=20)
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T1707:free" in keys
    e = setup(rules, {"hand": ["T1707"]}, {},
              filler="T001", deck_size=20)
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T1707:free" not in keys
    assert "play:T1707" not in keys      # マナも無いので通常召喚も不可


def test_pilot725_tap_to_cancel_attack(rules):
    """相手の攻撃を T1707 のタップで中止すると、
    自分のシールドは減らない。対照（中止しない）では
    1枚ブレイクされる（判別）。"""
    def opp_attack(player, keys):
        if player == 1 and "attack:T001:player" in keys:
            return "attack:T001:player"
        return None

    e = setup(rules, {"bz": ["T1707"]}, {"bz": ["T001"]},
              filler="T002", deck_size=20)
    shields0 = len(e.zlist("shield", 0))
    _drive(e, on_attack=opp_attack, on_yes_no=True, stop_turn=3)
    assert len(e.zlist("shield", 0)) == shields0    # 中止したのでブレイクなし
    e = setup(rules, {"bz": ["T1707"]}, {"bz": ["T001"]},
              filler="T002", deck_size=20)
    _drive(e, on_attack=opp_attack, on_yes_no=False, stop_turn=3)
    assert len(e.zlist("shield", 0)) == shields0 - 1  # 中止しなければブレイク


def _attack_with_mei(e, stop_turn=None):
    def my_attack(player, keys):
        if player == 0 and "attack:T1708:player" in keys:
            return "attack:T1708:player"
        return None
    _drive(e, on_attack=my_attack, on_yes_no=True, stop_turn=stop_turn)


def test_pilot725_mei_wins_with_seven_dreammates(rules):
    """ドリームメイト7体で攻撃が通るとゲームに勝つ。"""
    e = setup(rules, {"bz": ["T1708"] * 7}, {},
              filler="T002", deck_size=20)
    _attack_with_mei(e)
    assert e.s.result is not None and e.s.result["winner"] == 0


def test_pilot725_mei_cancels_below_seven(rules):
    """7体未満では攻撃が中止され、相手のシールドは減らない。"""
    e = setup(rules, {"bz": ["T1708"] * 3}, {},
              filler="T002", deck_size=20)
    shields1 = len(e.zlist("shield", 1))
    _attack_with_mei(e, stop_turn=3)
    assert e.s.result is None
    assert len(e.zlist("shield", 1)) == shields1


FORM_T1709 = {
    "id": "T1709", "name": "紋章型",
    "types": ["spell"], "civs": ["light", "water"],
    "cost": 3, "mana": 1,
    "text": ("マナゾーンに置く時、このカードはタップして置く。"
             "革命０トリガー：クリーチャーが自分を攻撃する時、"
             "自分のシールドが１つもなければ、この呪文をコストを"
             "支払わずに唱えてもよい。自分の山札の上から３枚を"
             "表向きにする。その中に光のクリーチャー、水の"
             "クリーチャー、呪文があれば、この攻撃を中止させ、"
             "自分はこのターン、もう攻撃されない。この呪文を、"
             "唱えた後、自分の墓地に置くかわりに山札に加えて"
             "シャッフルする。"),
    "abilities": [
        {"kind": "declare", "zone": "hand",
         "when": {"event": "attack", "target": "player"},
         "if": {"all": [
             {"is_turn": "opp"},
             {"cmp": [{"count": {"zone": "shield", "owner": "you"}},
                      "==", 0]},
         ]},
         "effect": [{"op": "play_free", "select": {"ref": "self"}}]},
        {"kind": "replace", "zone": "hold",
         "when": {"event": "move", "to": "graveyard",
                  "reason": "resolve", "subject": "self"},
         "instead": [
             {"op": "move", "select": {"ref": "self"},
              "to": "deck", "reason": "return"},
             {"op": "shuffle", "player": "you"},
         ]},
    ],
    "spell": [
        {"op": "choose",
         "select": {"zone": "deck", "owner": "you", "from_top": 3,
                    "look": True, "count": "all"},
         "as": "pile"},
        {"op": "if",
         "cond": {"exists": {"ref": "pile", "filter": {"any_of": [
             {"civs": ["light"], "types": ["creature"]},
             {"civs": ["water"], "types": ["creature"]},
             {"types": ["spell"]},
         ]}}},
         "then": [
             {"op": "cancel_attack"},
             {"op": "action_limit", "player": "opp", "attack": 0,
              "until": "opp_next_turn"},
         ]},
    ],
}


def test_pilot725_parse_t1709():
    d = find(PROTO, "T1709")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1709
    parse_card(d, TABLES)


def _monsho_drive(e, declare=True, charge_away=False, limit=120):
    """紋章型の検証ドライバ。相手ターン2の攻撃判断の回数を返す。"""
    attacks_turn2 = 0
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "declare_attack":
            if declare:
                e.answer([keys.index("declare:T1709:0")])
            else:
                e.answer([])
        elif kind == "attack" and d.get("player") == 1:
            if e.s.turn == 2:
                attacks_turn2 += 1
            pick = next((k for k in keys if k.startswith("attack:")),
                        "pass")
            e.answer([keys.index(pick)])
        elif kind == "charge":
            if charge_away and "charge:T1709" in keys:
                e.answer([keys.index("charge:T1709")])
            else:
                e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind in ("declare_strigger", "declare_sback"):
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if e.s.turn >= 5:
            break
    return attacks_turn2


def test_pilot725_monsho_cancels_and_limits(rules):
    """革命０で唱えた紋章型: 山札上が光なら攻撃は中止され
    （シールド0でも負けない）、そのターン相手はもう攻撃
    できない（攻撃判断は1回だけ）。次の相手ターンには
    制限が切れて攻撃が通る（判別）。唱えた後は墓地でなく
    山札側へ戻る（replace）。"""
    e = setup(rules, {"hand": ["T1709"], "shield": [],
                      "deck": ["T004"] * 23},
              {"bz": ["T001", "T002"]}, filler="T002", deck_size=23)
    attacks = _monsho_drive(e, charge_away=True)
    assert attacks == 1                       # 2体目の攻撃判断が出ない
    assert "T1709" not in _defns(e, "graveyard", 0)   # 置換で墓地へ行かない
    # 次の相手ターン（ターン4）には制限が切れ、攻撃が通って負ける
    assert e.s.result is not None and e.s.result["winner"] == 1


def test_pilot725_monsho_no_match_no_cancel(rules):
    """山札上がすべて闇のクリーチャーなら条件不成立で
    攻撃は中止されず、シールド0の自分は負ける（判別）。"""
    e = setup(rules, {"hand": ["T1709"], "shield": [],
                      "deck": ["T008"] * 23},
              {"bz": ["T001", "T002"]}, filler="T002", deck_size=23)
    _monsho_drive(e)
    assert e.s.result is not None and e.s.result["winner"] == 1
    assert e.s.result["reason"] == "direct_attack"
