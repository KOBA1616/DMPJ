"""語彙パイロット第609弾: shield_force
（シールド・フォースで得る能力が常在型の全体付与、
pure 1件）。

新規語彙なし。部品はすべて確立済み:
- マナ進化は evolve_from {civs, types} ＋
  evolve_zone: mana（第95弾）。
- シールド・フォースは出す時の trigger
  {event: move, subject: self, to: bz} ＋
  op sforce_link と、得る能力への sforce: true 印
  （第166弾）。得る能力は誘発に限らず常在型でも
  ゲートされる（第166弾の core.abilities ゲート）。
- 得る能力「自分のクリーチャーは、それよりパワーの
  小さいクリーチャーにブロックされない」は
  dmrp22-023 の登録形そのまま: static
  {affects: {zone: bz, owner: you, filter:
  {types: [creature]}}, mod: {deny: [{action:
  be_blocked, other: {power_le: {sum:
  [{power_of: {ref: self}}, -1]}}}]}}。
  ref: self は affects の対象（攻撃クリーチャー）
  ごとに評価される。
- T1529 キリンソーヤ型: dmex16-080 と同形。
踏み台: T001（自然クリーチャー。進化元とマナ）、
T068（パワー5000の自軍攻撃役）、T1015（パワー
4000のブロッカー＝攻撃役より小さい）、T1037
（パワー6000のブロッカー＝攻撃役以上）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1529 = (
    "マナ進化：自然のクリーチャーを１体自分のマナゾーンから"
    "選び、このクリーチャーをその上に重ねつつ出す。\n"
    "シールド・フォース（このクリーチャーを出す時、自分の"
    "シールドを１つ選んでもよい。そのシールドがシールド"
    "ゾーンにある間、このクリーチャーは次の能力を得る）\n"
    "自分のクリーチャーは、それよりパワーの小さい"
    "クリーチャーにブロックされない。")

FORM_1529 = {
    "id": "T1529", "name": "T1529 キリンソーヤ型",
    "types": ["creature", "evolution"], "civs": ["nature"],
    "cost": 3, "power": 5000, "races": ["ドリームメイト"],
    "mana": 1,
    "evolve_from": {"civs": ["nature"], "types": ["creature"]},
    "evolve_zone": "mana", "text": TEXT_1529,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "subject": "self", "to": "bz"},
         "effect": [{"op": "sforce_link"}]},
        {"kind": "static", "sforce": True,
         "affects": {"zone": "bz", "owner": "you",
                     "filter": {"types": ["creature"]}},
         "mod": {"deny": [
             {"action": "be_blocked",
              "other": {"power_le": {"sum": [
                  {"power_of": {"ref": "self"}}, -1]}}}]}}],
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot609_parse_and_skeleton():
    d = find(PROTO, "T1529")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1529
    parse_card(d, TABLES)


def _summon(e, link=True):
    """手札から T1529 をマナ進化で出し、シールド・
    フォースの選択まで処理して自分の攻撃決定で止める。
    進化元は choose_evo_source で選び、紐付けは
    その後の choose_cards（min 0）で選ぶ。マナ進化は
    進化元とは別にコスト分のマナが要る（実測）。"""
    played = False
    for _ in range(400):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 \
                and not played and "play:T1529" in keys:
            e.answer([keys.index("play:T1529")])
            played = True
            continue
        if played and d["kind"] == "attack" and d["player"] == 0:
            return
        if d["kind"] == "choose_evo_source":
            e.answer([0])
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards" and d["player"] == 0:
            e.answer([0] if link else [])   # 紐付けるシールド
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("攻撃決定に到達しなかった")


def _linked_shield(e, player=0):
    return [c for c in e.zlist("shield", player)
            if e.s.cards[c].sforce_of is not None]


def _watch_block(e):
    """宣言済みの攻撃について、相手のブロック決定が
    提示されればその選択肢キーを返す。提示されずに
    攻撃が解決したら None を返す（ブロック決定自体が
    出ないのが「ブロックされない」の観測形）。"""
    for _ in range(400):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "block" and d["player"] == 1:
            return keys
        if d["kind"] == "attack" and d["player"] == 0:
            return None
        if d["player"] == 1 and d["kind"] in ("charge", "main"):
            return None
        if d["kind"] == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("攻撃が解決しなかった")


def _attack_block_keys(e, attacker):
    """自分の攻撃決定で attacker がプレイヤーを攻撃し、
    その攻撃への相手のブロック決定のキーを返す
    （ブロック決定が提示されなければ None）。"""
    for _ in range(400):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0:
            key = f"attack:{attacker}:player"
            if key in keys:
                e.answer([keys.index(key)])
                return _watch_block(e)
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("攻撃決定に到達しなかった")


def _setup(rules, blocker):
    return setup(rules,
                 {"hand": ["T1529"], "mana": ["T001"] * 4,
                  "bz": ["T068", "T068"], "shield": ["T001"] * 5},
                 {"bz": [blocker], "shield": ["T001"] * 5},
                 filler="T001", deck_size=20)


def test_pilot609_linked_smaller_blocker_cannot_block(rules):
    """紐付けあり: パワー5000の攻撃は、パワー4000の
    ブロッカー（より小さい）にブロックされない
    （ブロック決定自体が提示されず、シールドが割れる）。"""
    e = _setup(rules, "T1015")
    _summon(e, link=True)
    assert len(_linked_shield(e)) == 1
    assert len(e.zlist("shield", 1)) == 5
    keys = _attack_block_keys(e, "T068")
    assert keys is None
    assert len(e.zlist("shield", 1)) == 4


def test_pilot609_unlinked_blocker_can_block(rules):
    """対照: 紐付けなければブロックできる。"""
    e = _setup(rules, "T1015")
    _summon(e, link=False)
    assert _linked_shield(e) == []
    keys = _attack_block_keys(e, "T068")
    assert any("T1015" in k for k in keys), keys


def test_pilot609_bigger_blocker_can_block(rules):
    """対照: 紐付けがあっても、攻撃役以上のパワー6000の
    ブロッカーはブロックできる。"""
    e = _setup(rules, "T1037")
    _summon(e, link=True)
    assert len(_linked_shield(e)) == 1
    keys = _attack_block_keys(e, "T068")
    assert any("T1037" in k for k in keys), keys


def test_pilot609_link_lost_restores_block(rules):
    """紐付いたシールドがシールドゾーンを離れると、
    小さいブロッカーでもブロックできるようになる。"""
    e = _setup(rules, "T1015")
    _summon(e, link=True)
    keys = _attack_block_keys(e, "T068")
    assert keys is None     # 1回目の攻撃はブロックされない
    linked = _linked_shield(e)
    assert len(linked) == 1
    e._raw_move(linked[0], "graveyard")
    assert _linked_shield(e) == []
    keys = _attack_block_keys(e, "T068")
    assert keys is not None and any("T1015" in k for k in keys), keys
