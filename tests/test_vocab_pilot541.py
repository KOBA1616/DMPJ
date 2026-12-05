"""語彙パイロット第541弾: cannot_lose_game_grant（バトル勝利で敗北防止を付与）。

rejects の gap `cannot_lose_game_grant` は純粋1件
（dm23bd4-016 リュウセイ・天下五剣カイザー）。不足は
「バトルに勝った時、次の自分のターンのはじめまで、自分は
ゲームに負けない」という期限つき敗北防止の付与で、第188弾の
op no_lose（player / duration つき）が既にある。static 専用の
ability キー no_lose とは別経路で、誘発の effect に
{op: no_lose, player: you, duration: until_next_own_turn_start}
と書く確立形（dm25ex3-rp4s08 の「置かれた時、そのターン
負けない」が duration: end_of_turn で先例）。本弾は新語彙・
エンジン変更なしで、battle_win 誘発から期限つき no_lose が
継続的効果に載り、次の自分のターンのはじめに落ちることを
実挙動で固定する。

proto T1435 = リュウセイ・天下五剣カイザー型。
"""
import copy
import json
from pathlib import Path

import pytest

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()
SCHEMA = json.loads((ROOT / "data" / "schema" / "card.schema.json")
                    .read_text(encoding="utf-8"))

FORM_KAISER = {
    "id": "T1435", "name": "リュウセイ・天下五剣カイザー型",
    "types": ["creature"], "civs": ["fire", "nature"], "cost": 8,
    "power": 14000,
    "races": ["レッド・コマンド・ドラゴン", "ハンター"],
    "mana": 1,
    "keywords": ["speed_attacker", "triple_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [{"op": "modify", "select": {"ref": "self"},
                     "mod": {"allow": [{"action": "attack_creature",
                                        "other": {"tapped": False}}]},
                     "duration": "end_of_turn"}]},
        {"kind": "trigger",
         "when": {"event": "battle_win", "subject": "self"},
         "effect": [{"op": "no_lose", "player": "you",
                     "duration": "until_next_own_turn_start"}]},
    ],
    "text": ("スピードアタッカー\nマッハファイター\nT・ブレイカー\n"
             "このクリーチャーがバトルに勝った時、次の自分のターン"
             "のはじめまで、自分はゲームに負けない。"),
}


def test_skeleton():
    d = find(PROTO, "T1435")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_KAISER


def test_parse():
    parse_card(find(PROTO, "T1435"), TABLES)


def test_schema():
    import jsonschema
    jsonschema.validate(find(PROTO, "T1435"), SCHEMA)


def test_invalid_forms():
    # no_lose op に未知の引数
    bad = copy.deepcopy(FORM_KAISER)
    bad["abilities"][1]["effect"][0]["zone"] = "bz"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    # 未知の duration
    bad = copy.deepcopy(FORM_KAISER)
    bad["abilities"][1]["effect"][0]["duration"] = "forever"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _no_lose_players(e):
    return sorted(ce["no_lose"]["player"] for ce in e.s.continuous
                  if ce.get("no_lose"))


def test_battle_win_grants_no_lose_until_next_own_turn(rules):
    """T1435 が T001 とのバトルに勝つと、自分の no_lose が
    継続的効果に載る。相手のターン中も残り、次の自分の
    ターンのはじめ（charge 決定の時点）には落ちている。"""
    e = setup(rules,
              {"bz": ["T1435"]},
              {"bz": ["T001"]})
    # 相手の T001 はタップ状態（通常の攻撃対象になるよう）
    for c in e.zlist("bz", 1):
        if e.s.cards[c].controller == 1:
            e.s.cards[c].tapped = True
    st = {}
    snap = {}

    def hook(e, d, keys):
        if st.get("attacked") and "after_win" not in snap \
                and d["player"] == 1:
            # 自分のターンが終わって相手へ渡った最初の決定。
            # この局面で no_lose を作れるのはバトル勝利の誘発だけ
            snap["after_win"] = _no_lose_players(e)
        if d["kind"] == "main" and d["player"] == 0 and "pass" in keys:
            return [keys.index("pass")]
        if d["kind"] == "attack" and d["player"] == 0 \
                and not st.get("attacked"):
            if "attack:T1435:T001" in keys:
                st["attacked"] = True
                return [keys.index("attack:T1435:T001")]
            return [keys.index("no_attack")] if "no_attack" in keys else None
        if st.get("attacked") and d["kind"] == "charge" \
                and d["player"] == 1 and "opp_turn" not in snap:
            snap["opp_turn"] = _no_lose_players(e)
        if st.get("attacked") and d["kind"] == "charge" \
                and d["player"] == 0 and "opp_turn" in snap:
            snap["next_own"] = _no_lose_players(e)
            return "stop"
        return None

    for _ in range(900):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        ans = hook(e, d, keys)
        if ans == "stop":
            break
        if ans is not None:
            e.answer(ans)
            continue
        kind = d["kind"]
        if kind == "pay_mana":
            e.answer([0])
        elif kind == "block":
            e.answer([keys.index("no_block")])
        elif kind == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif "no_attack" in keys:
            e.answer([keys.index("no_attack")])
        else:
            e.answer(list(range(d.get("min", 0))))
    else:
        raise AssertionError("drive did not finish")
    assert st.get("attacked")
    # バトルに勝った直後: 自分（player 0）の no_lose が載っている
    assert snap.get("after_win") == [0]
    # 相手のターン中も残る
    assert snap.get("opp_turn") == [0]
    # 次の自分のターンのはじめには落ちている
    assert snap.get("next_own") == []
