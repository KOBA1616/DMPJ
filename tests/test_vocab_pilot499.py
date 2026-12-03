"""語彙パイロット第499弾:
battle_win_power_difference（バトルに勝った時、
負けたクリーチャーよりパワーが4000以上
大きければ、相手のシールドを1枚ブレイク
する、pure 2件全件）
— ドリフト（battle_win 誘発＋power_of の
event.opponent / event.subject 参照＋
delayed_trigger のターン監視）。

先行弾（第379弾頃・第414弾・第423弾・
第458弾）では「勝敗イベントの相手パワーを
参照する条件形が未確立」として見送られて
きたが、その後に確立した部品で覆る:

- バトル勝利の誘発は trigger {when:
  {event: battle_win, subject: self}}
  （登録先例多数。第306弾は battle_win ＋
  name_of: event.opponent の組み合わせ）。
- 「負けたクリーチャーのパワー」は式の
  イベント参照 {power_of: {ref:
  event.opponent}}（基盤 expr-event-ref。
  battle_win レコードは opponent キーを
  持つ＝combat.py）。勝者のパワーは
  {power_of: self}（呪文版は event.subject）。
- 「相手のシールドを1枚ブレイクする」は
  {op: break, count: 1}（登録済み
  dm10-092 のサイレントスキル形）。
- 呪文版の「このターン、自分のクリーチャー
  がバトルに勝った時」は delayed_trigger
  {when: {event: battle_win, subject:
  {owner: you, filter: {types: [creature]}}},
  once: false, duration: end_of_turn} で
  ターン監視し、条件は効果内の if op で
  受ける（delayed_trigger op に if 引数は
  無い。解決 env には event が入る）。

対象は pure 2件全件:
- dm35-013 黒神龍ギザバッカル
  （闇 / コスト7 / パワー9000、proto
  T1358 型、alias 無し）
- dm35-019 ぶちかまし・ギザスマッシュ
  （自然 / コスト3 呪文、proto T1359 型、
  alias 無し）
対象 id は real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml /
proto.yaml / converted.yaml のいずれにも
未登録（選定段階で実測。canon は両件とも
自身と一致することも確認済み）。

センサス（rejects 1,777件）: pure
1,631件 / multi 128件 / 空 gaps 18件。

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

_COND_SELF = {"cmp": [{"power_of": "self"}, ">=",
                      {"sum": [{"power_of": {"ref": "event.opponent"}},
                               4000]}]}
_COND_EVENT = {"cmp": [{"power_of": {"ref": "event.subject"}}, ">=",
                       {"sum": [{"power_of": {"ref": "event.opponent"}},
                                4000]}]}

FORM_GIZA = {
    "id": "dm35-013", "name": "黒神龍ギザバッカル",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 7, "power": 9000,
    "races": ["ドラゴン・ゾンビ"],
    "mana": 1,
    "text": ("ブロッカー\n"
             "このクリーチャーがバトルに勝った時、負けたクリーチャーより"
             "パワーが4000以上大きければ、このクリーチャーは相手の"
             "シールドを１枚ブレイクする。\n"
             "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)"),
    "keywords": ["blocker", "double_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "battle_win", "subject": "self"},
         "if": _COND_SELF,
         "effect": [{"op": "break", "count": 1}]}]}

FORM_SMASH = {
    "id": "dm35-019", "name": "ぶちかまし・ギザスマッシュ",
    "types": ["spell"], "civs": ["nature"],
    "cost": 3, "mana": 1,
    "text": ("このターン、バトルゾーンにある自分のクリーチャーすべての"
             "パワーは+2000される。\n"
             "このターン、自分のクリーチャーがバトルに勝った時、負けた"
             "クリーチャーよりパワーが4000以上大きければ、そのクリーチャー"
             "は相手のシールドを１枚ブレイクする。"),
    "spell": [
        {"op": "modify",
         "select": {"zone": "bz", "owner": "you",
                    "filter": {"types": ["creature"]}, "count": "all"},
         "mod": {"power": 2000}, "duration": "end_of_turn"},
        {"op": "delayed_trigger",
         "when": {"event": "battle_win",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"]}}},
         "once": False, "duration": "end_of_turn",
         "effect": [{"op": "if", "cond": _COND_EVENT,
                     "then": [{"op": "break", "count": 1}]}]}]}

FORMS = {"dm35-013": FORM_GIZA, "dm35-019": FORM_SMASH}
PROTO_OF = {"dm35-013": "T1358", "dm35-019": "T1359"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _drive_attack(e, attacker, target_defn, stop=None, limit=1500):
    """attacker（defn）が target_defn のタップした
    クリーチャーを攻撃し、stop が真になるまで進める。"""
    attacked = {}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            return attacked
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        hit = [k for k in keys
               if k.startswith(f"attack:{attacker}:")
               and target_defn in k]
        if kind == "attack" and hit and not attacked:
            e.answer([keys.index(hit[0])])
            attacked["yes"] = True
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
            return attacked
    raise AssertionError("limit reached")


def _tap_all(e, player, defn):
    for c in e.zlist("bz", player):
        if e.s.cards[c].defn == defn:
            e.s.cards[c].tapped = True


def _shields(e, player):
    return len(e.zlist("shield", player))


# ---------- parse / validation ----------

def test_pilot499_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords",
                  "abilities", "spell"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]
        if "spell" in form:
            assert d.spell == form["spell"]


def test_pilot499_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]
        if "spell" in form:
            assert d.spell == form["spell"]


def test_pilot499_invalid_forms():
    bad = copy.deepcopy(FORM_GIZA)
    bad["abilities"][0]["effect"][0]["bogus"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_SMASH)
    bad["spell"][1]["duration"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot499_giza_breaks_on_exact_4000_diff(rules):
    """ギザバッカル型: パワー9000でパワー5000に
    バトルで勝つと、差がちょうど4000なので
    相手のシールドを1枚ブレイクする。"""
    e = _build(rules,
               {"bz": ["T1358"], "deck": ["T001"] * 15},
               {"bz": ["T068"], "deck": ["T001"] * 15})
    _tap_all(e, 1, "T068")
    before = _shields(e, 1)
    attacked = _drive_attack(e, "T1358", "T068",
                             stop=lambda e: e.s.active == 1)
    assert attacked.get("yes")
    assert any(e.s.cards[c].defn == "T068"
               for c in e.zlist("graveyard", 1))
    assert _shields(e, 1) == before - 1


def test_pilot499_giza_no_break_below_4000_diff(rules):
    """ギザバッカル型: パワー7000に勝っても
    差が2000しかないのでブレイクしない。"""
    e = _build(rules,
               {"bz": ["T1358"], "deck": ["T001"] * 15},
               {"bz": ["T198"], "deck": ["T001"] * 15})
    _tap_all(e, 1, "T198")
    before = _shields(e, 1)
    attacked = _drive_attack(e, "T1358", "T198",
                             stop=lambda e: e.s.active == 1)
    assert attacked.get("yes")
    assert any(e.s.cards[c].defn == "T198"
               for c in e.zlist("graveyard", 1))
    assert _shields(e, 1) == before


def test_pilot499_smash_breaks_with_power_bonus(rules):
    """ギザスマッシュ型: 呪文で+2000された
    パワー3000（実質5000）がパワー1000に勝つと、
    差4000で相手のシールドを1枚ブレイクする。"""
    e = _build(rules,
               {"hand": ["T1359"], "mana": ["T001"] * 3,
                "bz": ["T004"], "deck": ["T001"] * 15},
               {"bz": ["T008"], "deck": ["T001"] * 15})
    _tap_all(e, 1, "T008")
    before = _shields(e, 1)
    # まず呪文を唱える
    played = {}
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "main" and "play:T1359" in keys \
                and not played:
            e.answer([keys.index("play:T1359")])
            played["yes"] = True
        elif kind == "attack":
            break
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert played.get("yes")
    attacked = _drive_attack(e, "T004", "T008",
                             stop=lambda e: e.s.active == 1)
    assert attacked.get("yes")
    assert _shields(e, 1) == before - 1


def test_pilot499_no_spell_no_break_same_battle(rules):
    """対照: 呪文なしでは同じバトル（3000対1000、
    差2000）でブレイクしない。"""
    e = _build(rules,
               {"bz": ["T004"], "deck": ["T001"] * 15},
               {"bz": ["T008"], "deck": ["T001"] * 15})
    _tap_all(e, 1, "T008")
    before = _shields(e, 1)
    attacked = _drive_attack(e, "T004", "T008",
                             stop=lambda e: e.s.active == 1)
    assert attacked.get("yes")
    assert any(e.s.cards[c].defn == "T008"
               for c in e.zlist("graveyard", 1))
    assert _shields(e, 1) == before
