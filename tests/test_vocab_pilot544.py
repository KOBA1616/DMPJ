"""語彙パイロット第544弾: mana_enters_untapped（多色カードをマナゾーンに
置く時、かわりにアンタップして置く置換）。

    多色カードをタップして自分のマナゾーンに置く時、かわりに
    アンタップして置く。

多色カードのマナ配置時タップはエンジンの _raw_move が移動そのものに
焼き付けている（405.1）。置換の instead で移動を自分で実行しても、
instead 内のイベントは capture されて束の最後に適用されるため、
「move の後に untap op」を並べても untap が先に空転する。そこで本弾で
move op に untapped フラグ（既存の tapped フラグの対）を追加した:
イベントに untapped が付いていれば、_apply_move が _raw_move の後に
タップを外す。instead = [move {ref: event.subject} → mana
reason: charge, untapped: true]。when は
{event: move, to: mana, subject: {owner: you, filter: {multicolor: true}}}。
エンジン変更は opvocab / ops.py の @op 宣言 / events.py の3点＋
card.schema.json 再生成（差分は move op への untapped 追加のみ）。

proto: T1439 = 多色マナアンタップ置換型（自然・コスト3・パワー2000）、
T1440 = 多色フィラー（光/水。proto に多色カードが無かったため追加）。
"""
import copy

import json

import pytest
from pathlib import Path

from dmsim import load_rules  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

BASE = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((BASE / "data" / "schema" / "card.schema.json")
                    .read_text(encoding="utf-8"))


def _proto(cid):
    d = find(PROTO, cid)
    assert d is not None, cid
    return d


FORM_YUKIGON = {
    "id": "T1439", "name": "T1439 多色マナアンタップ置換型",
    "types": ["creature"], "civs": ["nature"], "cost": 3, "power": 2000,
    "races": ["スノーフェアリー", "ドリームメイト"], "mana": 1,
    "abilities": [
        {"kind": "replace",
         "when": {"event": "move", "to": "mana",
                  "subject": {"owner": "you",
                              "filter": {"multicolor": True}}},
         "instead": [
             {"op": "move", "select": {"ref": "event.subject"},
              "to": "mana", "reason": "charge", "untapped": True}]}],
    "text": "多色カードをタップして自分のマナゾーンに置く時、かわりにアンタップして置く。",
}


def test_skeleton_yukigon():
    d = _proto("T1439")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_YUKIGON


TABLES = load_tables()


def test_parse():
    for cid in ("T1439",):
        parse_card(find(PROTO, cid), TABLES)


def test_schema():
    import jsonschema
    for cid in ("T1439",):
        jsonschema.validate(find(PROTO, cid), SCHEMA)


def test_invalid_forms():
    d = copy.deepcopy(_proto("T1439"))
    d["abilities"][0]["when"]["to"] = "vault"      # 存在しないゾーン
    with pytest.raises(DefError):
        parse_card(d, TABLES)
    d = copy.deepcopy(_proto("T1439"))
    d["abilities"][0]["when"]["event"] = "explode"  # 存在しないイベント
    with pytest.raises(DefError):
        parse_card(d, TABLES)


# ---------- 実挙動 ----------

def _charge_and_stop(e, target_defn, player):
    """player のチャージで target_defn を置き、解決直後の状態で止める。

    チャージの後、メインでやることが無いと決定自体が出ずに次のターンへ
    進んでしまう（アンタップステップで戻る）ため、チャージに答えたら
    次の advance() で解決を確定させた時点で止める。
    """
    st = {}
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and e.s.active == player \
                and not st.get("charged"):
            hit = next((i for i, o in enumerate(d["options"])
                        if o.get("cid") is not None
                        and e.s.cards[o["cid"]].defn == target_defn), None)
            if hit is not None:
                e.answer([hit])
                st["charged"] = True
                e.advance()   # 移動と置換の解決を確定させる
                return st
            e.answer([keys.index("pass")])
            continue
        if d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif d["kind"] == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return st


def _mana_card(e, player, defn):
    return next((e.s.cards[c] for c in e.zlist("mana", player)
                 if e.s.cards[c].defn == defn), None)


def test_multicolor_charge_enters_untapped():
    """ユキゴン型がいる時、多色カードのチャージはアンタップで置かれる。"""
    e = setup(load_rules(), {"bz": ["T1439"], "hand": ["T1440"]}, {"bz": []})
    st = _charge_and_stop(e, "T1440", 0)
    assert st.get("charged")
    c = _mana_card(e, 0, "T1440")
    assert c is not None and c.tapped is False


def test_multicolor_charge_tapped_without_yukigon():
    """対照: ユキゴン型がいなければ多色チャージはタップして置かれる。"""
    e = setup(load_rules(), {"bz": [], "hand": ["T1440"]}, {"bz": []})
    st = _charge_and_stop(e, "T1440", 0)
    assert st.get("charged")
    c = _mana_card(e, 0, "T1440")
    assert c is not None and c.tapped is True


def test_opponent_charge_unaffected():
    """相手の多色チャージには影響しない（subject owner: you）。"""
    e = setup(load_rules(), {"bz": ["T1439"]}, {"hand": ["T1440"]})
    st = _charge_and_stop(e, "T1440", 1)
    assert st.get("charged")
    c = _mana_card(e, 1, "T1440")
    assert c is not None and c.tapped is True


def test_single_color_charge_normal():
    """単色カードのチャージは通常どおり（置換は発火しない）。"""
    e = setup(load_rules(), {"bz": ["T1439"], "hand": ["T001"]}, {"bz": []})
    st = _charge_and_stop(e, "T001", 0)
    assert st.get("charged")
    c = _mana_card(e, 0, "T001")
    assert c is not None and c.tapped is False
