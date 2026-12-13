"""語彙パイロット第602弾: genius_sympathy
（天才シンパシー＋召喚時CIPの全バウンス＆6体以上で勝利、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 天才シンパシーは通常のシンパシーと同じ static
  （zone: hand）の cost 形で、フィルタに civs を足し
  amount を -10 にしたもの（シンパシー自体は
  dm21-020・dmex09-003 の確立形。「自分の水の
  クリーチャー」は filter {types: [creature],
  civs: [water]}、下限は原文どおり cost_min: 0）。
- 「召喚によって出た時」は when {event: move,
  to: bz, reason: summon, subject: self}
  （第584弾の確立形。原文に「召喚によって」と
  あるため reason: summon を付ける）。
- 「相手は自身のクリーチャーをすべて山札に加えて
  シャッフルする」は move {owner: opp, count: all,
  to: deck, as: returned}＋shuffle {player: opp}。
  すべて戻すため選択の余地はなく、戻した枚数は
  move の as 束縛を {var: returned} で数える
  （第570弾の var 照合と同じ作法）。
- 「６体以上加えたら勝つ」は op if {cmp:
  [{var: returned}, ">=", 6]} then op win
  （win は第569弾の確立形）。
- T1522 ギュウジン丸型: dm26ex2-mc003 と同形
  （コストだけ 71→25 に縮小し、水クリーチャー
  2体で5・3体で0になる形で検証する）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1522 = ("天才シンパシー：自分の水のクリーチャー"
             "（このカードの実行コストを、自分の水の"
             "クリーチャー１体につき10少なくする。"
             "ただしコストは０以下にならない）"
             "ワールド・ブレイカー（このクリーチャーは、"
             "シールドをすべてブレイクする）"
             "このクリーチャーが召喚によって出た時、"
             "相手は自身のクリーチャーをすべて山札に"
             "加えてシャッフルする。こうして相手が"
             "６体以上山札に加えたら、自分はゲームに勝つ。")

FORM_1522 = {
    "id": "T1522", "name": "T1522 ギュウジン丸型",
    "types": ["creature"], "civs": ["water"], "cost": 25,
    "power": 15000, "races": ["ジ・アンサー"], "mana": 1,
    "keywords": ["world_breaker"], "text": TEXT_1522,
    "abilities": [
        {"kind": "static", "zone": "hand", "affects": "self",
         "mod": {"cost": {"amount": -10,
                          "count": {"zone": "bz", "owner": "you",
                                    "filter": {"types": ["creature"],
                                               "civs": ["water"]}}},
                 "cost_min": 0}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "reason": "summon", "subject": "self"},
         "effect": [
             {"op": "move",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]},
                         "count": "all"},
              "to": "deck", "reason": "return",
              "as": "returned"},
             {"op": "shuffle", "player": "opp"},
             {"op": "if",
              "cond": {"cmp": [{"var": "returned"}, ">=", 6]},
              "then": [{"op": "win"}]}]}],
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot602_parse_and_skeleton():
    d = find(PROTO, "T1522")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1522
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _main_keys(rules, p0, p1):
    """自分の最初の main 決定のキー一覧を返す。"""
    e = setup(rules, p0, p1, filler="T001", deck_size=20)
    for _ in range(200):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0:
            return e, keys
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の main に到達しなかった")


def test_pilot602_sympathy_two_water_creatures(rules):
    """水のクリーチャー2体で 25-20=5 になり、
    マナ5枚で召喚できる。"""
    _, keys = _main_keys(
        rules,
        {"hand": ["T1522"], "mana": ["T009"] + ["T001"] * 4,
         "bz": ["T009", "T009"], "shield": ["T001"] * 5},
        {"shield": ["T001"] * 5})
    assert "play:T1522" in keys


def test_pilot602_no_sympathy_without_water(rules):
    """対照: 場のクリーチャーが水でなければ軽減されず、
    マナ5枚では召喚できない（コスト25のまま）。"""
    _, keys = _main_keys(
        rules,
        {"hand": ["T1522", "T001"],
         "mana": ["T009"] + ["T001"] * 4,
         "bz": ["T001", "T001"], "shield": ["T001"] * 5},
        {"shield": ["T001"] * 5})
    assert "play:T001" in keys
    assert "play:T1522" not in keys


def _play_1522(rules, opp_bz):
    """T1522 を召喚し、CIP が解決した局面を返す。"""
    e = setup(rules,
              {"hand": ["T1522"], "mana": ["T009"] + ["T001"] * 4,
               "bz": ["T009", "T009"], "shield": ["T001"] * 5},
              {"bz": opp_bz, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    e._opp_deck_before = len(e.zlist("deck", 1))
    played = False
    for _ in range(600):
        if e.s.result:
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if played and d["kind"] == "attack" and d["player"] == 0:
            # CIP 解決後、自分の攻撃決定で止める
            # （相手ターン開始のドローより前に照合するため）
            break
        if not played and d["kind"] == "main" \
                and d["player"] == 0 and "play:T1522" in keys:
            e.answer([keys.index("play:T1522")])
            played = True
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played
    return e


def test_pilot602_cip_win_with_six_returned(rules):
    """相手のクリーチャー6体を山札に戻すと勝利する。
    相手のバトルゾーンは空になる。"""
    e = _play_1522(rules, ["T001"] * 6)
    assert e.s.result and e.s.result["winner"] == 0
    assert _defns(e, "bz", 1) == []


def test_pilot602_cip_no_win_with_five_returned(rules):
    """対照: 5体では勝たない。相手の場は空になり、
    戻した分だけ相手の山札が増える。"""
    e = _play_1522(rules, ["T001"] * 5)
    assert not e.s.result
    assert _defns(e, "bz", 1) == []
    # 戻した5枚の分だけ相手の山札が増える
    assert len(e.zlist("deck", 1)) == e._opp_deck_before + 5
