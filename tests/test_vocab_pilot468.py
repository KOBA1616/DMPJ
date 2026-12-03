"""語彙パイロット第468弾: 「自分の山札の最後の１枚を引いた
ことによって自分がゲームに負ける時、かわりに勝つ」
（deck_out_win、pure 2件）— ドリフト（real.yaml 登録済み
dmrp03-s03 の確立形）。

センサス（rejects 1,845件を取り直し）: pure 1,699件
（952家族）/ multi 127件 / 空 gaps 18件。範囲外:
gr_summon 147 / aura 108 / hyperdimensional_zone 105 /
dragheart 45 / psychic_filter 45 /
hyperdimensional_summon 39 / out_of_game 23 /
duelist_link 20 / outside_game 12 / pandora_shift 4。
在範囲の pure 家族はすべて4件以下。第450〜467弾で
個別評価して見送った候補群（cost_sum_of_revealed /
spell_replay / shield_manipulation / dokindam_gacha /
victory_icon_filter / climax_dorongo 等）と残置群は
覆す根拠が無く再提案しない。

選定根拠: deck_out_win の2件は同名カード
《水上第九院 シャコガイル》の別刷で、条項はすべて
real.yaml に手変換で登録済みの alias 刷 dmrp03-s03 の
確立形で表せる（ドリフト）:
- 出た時「自分の墓地を山札に加えてシャッフルする」=
  trigger {move to bz, self} → move {graveyard, all}
  to deck ＋ shuffle。
- 「相手のターンのはじめに、カードを５枚引き、
  自分の手札を３枚捨てる」= trigger {turn_start,
  player: opp} → draw 5 ＋ discard {hand, 3, up_to}。
- 山札最後の1枚の勝利置換 = replace {when: {event:
  draw, player: you}, if: {cmp: [{count: {zone: deck,
  owner: you}}, "==", 1]}, instead: [{op: win}]}。
partial の注記「山札切れの敗北を勝利に置き換える
語彙が無い」は dmrp03-s03 の確立形を見落とした古い
記録＝第455・456弾と同じ「注記が古いドリフト」の型。
追加語彙・エンジン・defs・スキーマ変更なし。

対象: 正本 dm26rp3-tr004（canon は自身。aliases は
[dm23ex2-cho002, dm23rp1-tr4, dm26sd1-p002f,
dmex06-018, dmrp03-s03, dmrp18-a17, dmrp18-b17] で、
rejects に独自行があるのは dm26sd1-p002f のみ。
alias の dmrp03-s03 が real.yaml に登録済みだが、
alias が real にある converted 登録は先例26件あり
問題なし）。dm26sd1-p002f は alias 畳み込みで解消。
両 id とも real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（実測済み）。

proto: T1290（dm26rp3-tr004 型）。判別役: T001。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import (  # noqa: E402
    DefError, load_rules, load_tables, parse_card)
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

NAME = "水上第九院 シャコガイル"
TEXT = ("T・ブレイカー\n"
        "このクリーチャーが出た時、自分の墓地を山札に加えてシャッフルする。\n"
        "相手のターンのはじめに、カードを５枚引き、自分の手札を３枚捨てる。\n"
        "自分の山札の最後の１枚を引いたことによって自分がゲームに負ける時、かわりに勝つ。")
ABILITIES = [
    {"kind": "trigger",
     "when": {"event": "move", "to": "bz", "subject": "self"},
     "effect": [
         {"op": "move",
          "select": {"zone": "graveyard", "owner": "you", "count": "all"},
          "to": "deck", "reason": "put"},
         {"op": "shuffle"}]},
    {"kind": "trigger",
     "when": {"event": "turn_start", "player": "opp"},
     "effect": [
         {"op": "draw", "player": "you", "count": 5},
         {"op": "discard",
          "select": {"zone": "hand", "owner": "you", "count": 3,
                     "up_to": True}}]},
    {"kind": "replace",
     "when": {"event": "draw", "player": "you"},
     "if": {"cmp": [{"count": {"zone": "deck", "owner": "you"}}, "==", 1]},
     "instead": [{"op": "win", "player": "you"}]},
]
FORM = {"id": "dm26rp3-tr004", "name": NAME,
        "types": ["creature"], "civs": ["water"], "cost": 9,
        "power": 13000, "races": ["ムートピア"], "mana": 1,
        "text": TEXT, "keywords": ["triple_breaker"],
        "abilities": ABILITIES}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1, deck_exact=(False, False)):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20,
                                  "deck_exact": list(deck_exact)})


def _drive(e, limit=600):
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))


# ---------- parse / validation ----------

NORMALIZED_TRIGGER2 = {
    "kind": "trigger",
    "when": {"event": "turn_start", "player": "opp"},
    "effect": [
        {"op": "draw", "player": "you", "count": 5},
        {"op": "move",
         "select": {"zone": "hand", "owner": "you", "count": 3,
                    "up_to": True},
         "to": "graveyard", "reason": "discard"}]}


def test_pilot468_proto_parse(rules):
    c = proto_card("T1290")
    for k in ("name", "types", "civs", "cost", "power",
              "races", "mana", "text"):
        assert c[k] == FORM[k], k
    assert c.get("keywords") == FORM["keywords"]
    assert c["abilities"] == FORM["abilities"]
    d = rules.cards["T1290"]
    # triple_breaker は static 1件に展開される
    assert [a["kind"] for a in d.abilities] == \
        ["static", "trigger", "trigger", "replace"]
    assert FORM["abilities"][0] in d.abilities
    assert NORMALIZED_TRIGGER2 in d.abilities  # discard は move に正規化
    assert FORM["abilities"][2] in d.abilities
    assert d.keywords == ["triple_breaker"]


def test_pilot468_form_raw_parse():
    d = parse_card(copy.deepcopy(FORM), TABLES)
    assert [a["kind"] for a in d.abilities] == \
        ["static", "trigger", "trigger", "replace"]
    assert FORM["abilities"][0] in d.abilities
    assert FORM["abilities"][2] in d.abilities
    assert d.keywords == ["triple_breaker"]


def test_pilot468_def_errors():
    def with_replace(ab):
        f = copy.deepcopy(FORM)
        f["abilities"] = [FORM["abilities"][0], FORM["abilities"][1], ab]
        return f

    base = FORM["abilities"][2]
    bad_op = with_replace(
        {**base, "instead": [{"op": "bogus_op"}]})
    bad_player = with_replace(
        {**base, "instead": [{"op": "win", "player": "bogus"}]})
    bad_cmp = with_replace(
        {**base, "if": {"cmp": [{"count": {"zone": "deck",
                                           "owner": "you"}},
                                "===", 1]}})
    for bad in (bad_op, bad_player, bad_cmp):
        with pytest.raises(DefError):
            parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_win_on_last_card_draw(rules):
    """山札が最後の1枚の時、ターン開始ドローが勝利に
    置換される（負けない）。"""
    e = _build(rules, {"bz": ["T1290"], "deck": ["T002"]},
               {"bz": ["T001"]}, deck_exact=(True, False))
    _drive(e)
    assert e.s.result is not None
    assert e.s.result["winner"] == 0


def test_no_win_with_two_cards_in_deck(rules):
    """判別: 山札に余裕があれば、相手ターン開始時の
    5ドローでも勝利置換は働かず通常処理になる
    （山札7枚 → 誘発で5ドロー3捨て → 次の自分の
    ターンのドローで山札1枚・手札3枚、勝敗なし）。"""
    e = _build(rules, {"bz": ["T1290"], "deck": ["T002"] * 7},
               {"bz": ["T001"]}, deck_exact=(True, False))
    for _ in range(60):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if e.s.turn >= 3:
            break
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "choose_cards":
            e.answer(list(range(d.get("max", 0))))  # 捨ては最大枚数
        else:
            e.answer(list(range(d.get("min", 0))))
    assert e.s.result is None
    assert len(e.zlist("deck", 0)) == 1  # 7 - 5（誘発）- 1（通常ドロー）
    assert len(e.zlist("hand", 0)) == 3  # 5 - 3（捨て）+ 1（通常ドロー）


def test_cip_graveyard_returns_to_deck(rules):
    """出た時: 墓地のカードすべてが山札に戻る。"""
    e = _build(rules,
               {"hand": ["T1290"], "mana": ["T1290"] * 9,
                "graveyard": ["T001", "T001", "T001"],
                "deck": ["T001"] * 10},
               {"bz": ["T001"], "deck": ["T001"] * 10})
    for _ in range(600):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d.get("player") == 0:
            hit = [i for i, k in enumerate(keys)
                   if k.startswith("play:T1290")]
            if hit:
                e.answer([hit[0]])
                continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if any(e.cdef(c).id == "T1290" for c in e.bz_tops(0)):
            # CIP 解決後の状態まで数ステップ進める
            for _ in range(20):
                d2 = e.advance()
                if d2 is None:
                    break
                k2 = [o["key"] for o in d2["options"]]
                if "pass" in k2:
                    e.answer([k2.index("pass")])
                else:
                    e.answer(list(range(d2.get("min", 0))))
            break
    assert any(e.cdef(c).id == "T1290" for c in e.bz_tops(0))
    assert e.zlist("graveyard", 0) == []
