"""語彙パイロット第576弾: untap_trigger
（このクリーチャーがアンタップされた時、山札を一番下の
２枚を残してすべて引き、S・トリガー付き呪文を好きな枚数
無料で唱え、S・トリガー付きクリーチャーを好きな数無料で
召喚する、pure 1件）。

新語彙なし。部品はすべて確立済み:
- 「アンタップされた時」は when {event: untap, subject: self}
  （登録済み dm24ex3-070 の先例。ターン開始の一括アンタップも
  状態が変わったものだけがレコードになる）。
- 「一番下の２枚を残してすべて引く」は draw の count に
  差分式 {sum: [{count: {zone: deck, owner: you}},
  {mul: [-1, 2]}]}（第559・564弾の差分式と同型。山札が
  ２枚以下なら count は 0 以下になり引かない）。
- 「好きな枚数唱える／好きな数召喚してもよい」は
  choose {zone: hand, filter: {types, keyword: s_trigger},
  count: any} で束縛し play_free {ref, count: all}
  （choose の count: any が 0 枚選択を含むため may は
  重ねない。dm22ex1-068 の choose＋play_free 形）。
- T1495 ガガ型: dmr02-s01 と同形。
- T1496 盾呪役: S・トリガー呪文の判別役（タップ効果。
  ドロー効果だと残り山札と合わせて山札切れ判定に触れる
  ため、山札に触れない効果にした）。
踏み台: T207（S・トリガー付きバニラ）/ T001（手札・マナ・盾・
相手クリーチャー役）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1495 = ("進化-自分の光のクリーチャー１体の上に置く。\n"
             "T・ブレイカー(このクリーチャーはシールドを３枚"
             "ブレイクする)\n"
             "このクリーチャーがアンタップされた時、自分の山札を"
             "一番下の２枚を残してすべて引く。その後、「S・"
             "トリガー」付き呪文を好きな枚数コストを支払わずに"
             "唱え、「S・トリガー」付きクリーチャーを好きな数"
             "コストを支払わずに召喚してもよい。")

FORM_1495 = {
    "id": "T1495", "name": "T1495 ガガ型",
    "types": ["creature", "evolution"], "civs": ["light"],
    "cost": 9, "power": 13000,
    "races": ["エンジェル・コマンド", "エイリアン"],
    "mana": 1,
    "evolve_from": {"civs": ["light"], "types": ["creature"]},
    "keywords": ["triple_breaker"],
    "text": TEXT_1495,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "untap", "subject": "self"},
         "effect": [
             {"op": "draw",
              "count": {"sum": [
                  {"count": {"zone": "deck", "owner": "you"}},
                  {"mul": [-1, 2]}]}},
             {"op": "choose",
              "select": {"zone": "hand", "owner": "you",
                         "filter": {"types": ["spell"],
                                    "keyword": "s_trigger"},
                         "count": "any"},
              "as": "sp"},
             {"op": "play_free",
              "select": {"ref": "sp", "count": "all"}},
             {"op": "choose",
              "select": {"zone": "hand", "owner": "you",
                         "filter": {"types": ["creature"],
                                    "keyword": "s_trigger"},
                         "count": "any"},
              "as": "cr"},
             {"op": "play_free",
              "select": {"ref": "cr", "count": "all"}}]}],
}


def test_pilot576_parse_and_skeleton():
    d = find(PROTO, "T1495")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1495
    parse_card(d, TABLES)
    parse_card(find(PROTO, "T1496"), TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)
            if e.s.cards[c].controller == p]


def _run(e, attack=True, choose_all=True):
    """自分の2回目の charge 決定（ターン2のはじめ、誘発の
    解決とターン開始ドローが終わった時点）まで進める。"""
    charges0 = 0
    for _ in range(600):
        d = e.advance()
        assert d is not None, "自分の2回目の charge に到達しなかった"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge":
            if d["player"] == 0:
                charges0 += 1
                if charges0 == 2:
                    return
            e.answer([keys.index("pass")])
        elif d["kind"] == "main":
            e.answer([keys.index("pass")])
        elif d["kind"] == "attack":
            if (d["player"] == 0 and attack and charges0 == 1
                    and "attack:T1495:player" in keys):
                e.answer([keys.index("attack:T1495:player")])
            else:
                e.answer([keys.index("pass")])
        elif d["kind"] == "block":
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer(list(range(d["min"])))
        elif d["kind"] == "choose_cards":
            e.answer(list(range(len(keys))) if choose_all else [])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の2回目の charge に到達しなかった")


def _opp_creature(e):
    return next(c for c in e.zlist("bz", 0)
                if e.s.cards[c].controller == 1)


def test_pilot576_untap_trigger_draws_and_frees(rules):
    """ターン1に攻撃してタップ → ターン2のはじめに
    アンタップして誘発: 山札20枚から下2枚を残して18枚引き、
    S・トリガー呪文 T1496 を無料で唱えて相手クリーチャーを
    タップし、S・トリガー付き T207 を無料で召喚する。
    ターン開始ドロー後の charge 時点で手札19・山札1。"""
    e = setup(rules,
              {"bz": ["T1495"], "hand": ["T1496", "T207"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5})
    _run(e)
    assert len(e.zlist("hand", 0)) == 19
    assert len(e.zlist("deck", 0)) == 1
    assert _defns(e, "bz", 0) == ["T1495", "T207"]
    assert _defns(e, "graveyard", 0) == ["T1496"]
    assert e.s.cards[_opp_creature(e)].tapped is True


def test_pilot576_no_trigger_without_tap(rules):
    """対照: 攻撃せずタップしなければ、ターン2のはじめに
    アンタップイベントは起きず誘発しない（手札はターン
    開始ドローの +1 のみ、山札は19枚のまま）。"""
    e = setup(rules,
              {"bz": ["T1495"], "hand": ["T1496", "T207"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5})
    _run(e, attack=False)
    assert len(e.zlist("hand", 0)) == 3
    assert len(e.zlist("deck", 0)) == 19
    assert _defns(e, "bz", 0) == ["T1495"]
    assert _defns(e, "graveyard", 0) == []
    assert e.s.cards[_opp_creature(e)].tapped is False


def test_pilot576_choose_none_keeps_cards(rules):
    """choose で 0 枚選べば、ドローだけが起きて呪文も
    クリーチャーも手札に残る（手札21・山札1）。"""
    e = setup(rules,
              {"bz": ["T1495"], "hand": ["T1496", "T207"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5})
    _run(e, choose_all=False)
    assert len(e.zlist("hand", 0)) == 21
    assert len(e.zlist("deck", 0)) == 1
    assert _defns(e, "bz", 0) == ["T1495"]
    assert _defns(e, "graveyard", 0) == []
    assert e.s.cards[_opp_creature(e)].tapped is False
