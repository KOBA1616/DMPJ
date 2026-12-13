"""第765弾（語彙追加バッチ第11弾・機構追加）: mod ignore_cannot_attack
（「攻撃できない能力／効果を無効にする」）。

- 「攻撃できない」は deny [attack_player] / [attack_player, attack_creature] で表現される。
  permits は 101.2 で deny を allow より優先するため、allow の付与では上書きできない
  （rejects の notes が繰り返し指摘してきた不足）。ignore_cannot_attack は chars 集約で
  対象クリーチャーに印を付け、permits が該当 action の deny を読み飛ばす。
- true: attack_player / attack_creature の禁止を両方無効化する。
  "player": プレイヤー攻撃の禁止だけを無効化する（「この効果でクリーチャーを
  攻撃することはできない」形）。
- 召喚酔いは _can_attack 側の判定（entered_turn）で別管理のため無効化の対象外
  （原文の「ただし、召喚酔いは無効にならない」と一致）。
- 届け方は静的（affects 形のロード）と modify（このターンの呪文）の両経路。
  どちらも chars の mod 合流を通るため同じ印になる。
"""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DMSIM_SKIP_CONVERTED", "0")   # full rules で読む

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules, proto_card  # noqa: E402
from tests.conftest import setup  # noqa: E402

PROTO_IDS = [f"T{i}" for i in range(1767, 1773)]
TABLES = load_tables()


@pytest.fixture(scope="module")
def rules765():
    return full_rules()


def _find(defn):
    c = proto_card(defn)
    if c is None:
        raise KeyError(defn)
    return c


def _cid(e, defn, player=0):
    for c in e.zlist("bz", player):
        if e.s.cards[c].defn == defn:
            return c
    raise KeyError(defn)


def test_pilot765_proto_parse():
    for did in PROTO_IDS:
        parse_card(_find(did), TABLES)


def test_pilot765_bad_value_rejected():
    d = _find("T1768")
    import copy
    bad = copy.deepcopy(d)
    bad["abilities"][0]["mod"]["ignore_cannot_attack"] = "creature"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def test_pilot765_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    import pathlib

    schema = json.loads((pathlib.Path(__file__).resolve().parent.parent
                         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for did in PROTO_IDS:
        errs = list(v.iter_errors(_find(did)))
        assert not errs, (did, [str(e) for e in errs])


def test_pilot765_control_without_lord(rules765):
    e = setup(rules765, {"bz": ["T1767", "T1771"]})
    b = _cid(e, "T1767")
    f = _cid(e, "T1771")
    assert not e.permits(b, "attack_player")        # cannot_attack_player の deny が効く
    assert e.permits(b, "attack_creature", f)       # クリーチャー攻撃は元々できる
    assert not e.permits(f, "attack_player")        # cannot_attack の deny が効く
    assert not e.permits(f, "attack_creature", b)


def test_pilot765_static_all(rules765):
    e = setup(rules765, {"bz": ["T1767", "T1771", "T1768"]})
    b = _cid(e, "T1767")
    f = _cid(e, "T1771")
    assert e.permits(b, "attack_player")            # deny [attack_player] が無効化される
    assert e.permits(f, "attack_player")            # deny 両方が無効化される
    assert e.permits(f, "attack_creature", b)


def test_pilot765_static_player_only(rules765):
    e = setup(rules765, {"bz": ["T1767", "T1771", "T1769"]})
    b = _cid(e, "T1767")
    f = _cid(e, "T1771")
    assert e.permits(b, "attack_player")
    assert e.permits(f, "attack_player")            # プレイヤー攻撃の禁止は無効化される
    assert not e.permits(f, "attack_creature", b)   # クリーチャー攻撃の禁止は残る


def test_pilot765_summoning_sickness_not_ignored(rules765):
    e = setup(rules765, {"bz": ["T1767", "T1768"]})
    b = _cid(e, "T1767")
    e.s.cards[b].entered_turn = e.s.turn            # 出たターンにする
    assert not e._can_attack(b)                     # 召喚酔いは無効化の対象外
    e.s.cards[b].entered_turn = e.s.turn - 1
    assert e._can_attack(b)


def test_pilot765_spell_one_turn(rules765):
    e = setup(rules765, {"bz": ["T1767"], "hand": ["T1770"], "mana": ["T1768", "T1768", "T1768"]})
    b = _cid(e, "T1767")
    assert not e.permits(b, "attack_player")
    # 呪文を唱える: メイン決定まで進めて play を選ぶ
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and "play:T1770" in keys:
            e.answer([keys.index("play:T1770")])
            break
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    else:
        raise AssertionError("play:T1770 not offered")
    # 解決後の最初の決定（同じターンの攻撃ステップ）で止めて確かめる。
    # それ以上進めるとターンが終わって継続的効果が切れてしまう
    d = e.advance()
    assert d is not None and d["kind"] == "attack"
    assert e.permits(b, "attack_player")            # このターンは無効化される
    keys = [o["key"] for o in d["options"]]
    assert "attack:T1767:player" in keys            # プレイヤー攻撃の選択肢が出る
