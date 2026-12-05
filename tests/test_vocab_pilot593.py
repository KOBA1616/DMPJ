"""語彙パイロット第593弾: compare_mana_count_with_opponents
（マナゾーンのカードが自分のより多い相手１人に
つき１枚、自分の山札の上から１枚目をタップして
マナゾーンに置く、pure 1件）。

新語彙なし。部品はすべて確立済み:
- 「相手１人につき」は２人戦では「相手のマナが
  自分より多いかどうか」の０/１に縮退する
  （第570弾 Disミンの「置いた相手１人につき」と
  同じ縮退の扱い）。条件は op: if の cmp に
  {count: {zone: mana, owner: opp}} >
  {count: {zone: mana, owner: you}}（count 式を
  cmp に書く形は登録先例あり。両辺とも式にできる）。
- 「山札の上から１枚目をタップしてマナゾーンに
  置く」は move {select: {zone: deck, owner: you,
  from_top: 1}, to: mana, reason: put,
  tapped: true}（第570弾の登録形）。
残っていた dm23bd7-007 は「多人数戦で相手ごとに
マナ枚数を比較する効果を表す語彙が無い」とされた
ドリフトで、エンジンが２人戦専用である以上、
縮退形で正確に表せる。
- T1513 霧消型: dm23bd7-007 と同形。
踏み台: T339（光マナ役）/ T001（山札・盾役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1513 = ("S・トリガー（この呪文をシールドゾーンから手札に"
             "加える時、コストを支払わずにすぐ唱えてもよい）\n"
             "マナゾーンのカードが自分のより多い相手１人につき"
             "１枚、自分の山札の上から１枚目をタップして"
             "マナゾーンに置く。")

FORM_1513 = {
    "id": "T1513", "name": "T1513 霧消型",
    "types": ["spell"], "civs": ["light"], "cost": 3,
    "mana": 1, "keywords": ["s_trigger"],
    "text": TEXT_1513,
    "spell": [
        {"op": "if",
         "cond": {"cmp": [
             {"count": {"zone": "mana", "owner": "opp"}},
             ">",
             {"count": {"zone": "mana", "owner": "you"}}]},
         "then": [
             {"op": "move",
              "select": {"zone": "deck", "owner": "you",
                         "from_top": 1},
              "to": "mana", "reason": "put", "tapped": True}]}],
}


def test_pilot593_parse_and_skeleton():
    d = find(PROTO, "T1513")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1513
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _run(rules, opp_mana):
    """T1513 を唱え、相手の charge 決定で止める。
    自分のマナは３枚（支払い後もゾーンの枚数は３）。"""
    e = setup(rules,
              {"hand": ["T1513"], "mana": ["T339"] * 3,
               "shield": ["T001"] * 5},
              {"mana": ["T001"] * opp_mana,
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            return e, played
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played \
                and "play:T1513" in keys:
            e.answer([keys.index("play:T1513")])
            played = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_pilot593_more_opponent_mana_puts_one(rules):
    """相手のマナ４枚＞自分の３枚なら、山札の上から
    １枚がタップしてマナゾーンに置かれる
    （マナ３→４、山札20→19、置かれたカードは
    タップ状態）。"""
    e, played = _run(rules, 4)
    assert played
    assert len(e.zlist("mana", 0)) == 4
    assert len(e.zlist("deck", 0)) == 19
    assert _defns(e, "graveyard", 0) == ["T1513"]
    new_mana = [c for c in e.zlist("mana", 0)
                if e.s.cards[c].defn == "T001"]
    assert len(new_mana) == 1
    assert e.s.cards[new_mana[0]].tapped is True


def test_pilot593_equal_mana_puts_nothing(rules):
    """対照: 相手のマナが自分と同じ３枚なら置かない
    （「より多い」場合だけ）。"""
    e, played = _run(rules, 3)
    assert played
    assert len(e.zlist("mana", 0)) == 3
    assert len(e.zlist("deck", 0)) == 20
    assert _defns(e, "graveyard", 0) == ["T1513"]


def test_pilot593_fewer_opponent_mana_puts_nothing(rules):
    """対照: 相手のマナが自分より少ない２枚でも
    置かない。"""
    e, played = _run(rules, 2)
    assert played
    assert len(e.zlist("mana", 0)) == 3
    assert len(e.zlist("deck", 0)) == 20
    assert _defns(e, "graveyard", 0) == ["T1513"]
