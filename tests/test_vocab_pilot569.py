"""語彙パイロット第569弾: tap_all_weaker_than_chosen
（タップした自分のクリーチャーよりパワーが小さい相手をすべてタップ、pure 1件）。

新規語彙は足さない:
- 呪文面「自分のクリーチャーを1体タップし、それよりパワーが小さい
  相手のクリーチャーをすべてタップする」は、choose で対象を束縛し
  （tap op には as が無いため）、tap {ref} の後、filter の
  power_le: {sum: [{power_of: {ref}}, -1]} で書ける
  （dm25bd1-014 インビンシブル・サンバーストの破壊版が登録先例）。
- クリーチャー面の勝利条件は trigger {when: {event: turn_end,
  player: you}, if: {all: [exists {ref: self, filter: {tapped: true}},
  cmp [手札 >= 10]]}, effect: [op: win]} の既存形。
残っていた dm22ex1-059 は split がこの組み合わせを組まなかった
だけのドリフトだった。
- T1487 iFormula型: dm22ex1-059 と同形（ツインパクト）。
踏み台: T1251（パワー6000バニラ）/ T1250（パワー7000バニラ）/
T001（パワー2000バニラ）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1487 = ("偽りの名 iFormula X： W・ブレイカー（このクリーチャーは"
             "シールドを２つブレイクする）\n"
             "自分のターンの終わりに、このクリーチャーがタップしていて、"
             "自分の手札が10枚以上あれば、自分はゲームに勝つ。"
             "／クリスティナ・フォール： 自分のクリーチャーを１体、"
             "タップする。その後、それよりパワーが小さい相手の"
             "クリーチャーをすべてタップする。")

FORM_1487 = {
    "id": "T1487", "name": "T1487 iFormula型",
    "text": TEXT_1487,
    "faces": [
        {"name": "偽りの名 iFormula X",
         "types": ["creature"], "civs": ["water"], "cost": 7,
         "power": 6000, "races": ["グレートメカオー", "アンノウン"],
         "mana": 1, "keywords": ["double_breaker"],
         "abilities": [
             {"kind": "trigger",
              "when": {"event": "turn_end", "player": "you"},
              "if": {"all": [
                  {"exists": {"ref": "self",
                              "filter": {"tapped": True}}},
                  {"cmp": [{"count": {"zone": "hand", "owner": "you"}},
                           ">=", 10]}]},
              "effect": [{"op": "win"}]}]},
        {"name": "クリスティナ・フォール",
         "types": ["spell"], "civs": ["light"], "cost": 1, "mana": 1,
         "spell": [
             {"op": "choose",
              "select": {"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]}, "count": 1},
              "as": "chosen"},
             {"op": "tap", "select": {"ref": "chosen"}},
             {"op": "tap",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "power_le": {"sum": [
                                        {"power_of": {"ref": "chosen"}},
                                        -1]}},
                         "count": "all"}}]},
    ],
}


def test_pilot569_parse_and_skeleton():
    d = find(PROTO, "T1487")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1487
    parse_card(d, TABLES)


def _tapped(e, p, defn):
    return [e.s.cards[c].tapped for c in e.zlist("bz", p)
            if e.s.cards[c].defn == defn
            and e.s.cards[c].controller == p]


def test_pilot569_spell_taps_only_weaker(rules):
    """呪文面: 自分のパワー6000をタップすると、相手のパワー2000だけが
    タップし、同パワー6000と大パワー7000はタップしない。"""
    e = setup(rules,
              {"hand": ["T1487"], "mana": ["T1446"],
               "bz": ["T1251", "T001"], "shield": ["T001"] * 5},
              {"bz": ["T001", "T1251", "T1250"],
               "shield": ["T001"] * 5})
    cast = False
    for _ in range(300):
        if cast and _tapped(e, 0, "T1251") == [True]:
            break
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and not cast \
                and "play:T1487:1" in keys:
            e.answer([keys.index("play:T1487:1")])
            cast = True
        elif d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "choose_cards":
            hit = next((i for i, o in enumerate(d["options"])
                        if e.s.cards[o["cid"]].defn == "T1251"), None)
            e.answer([hit] if hit is not None
                     else list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert cast
    assert _tapped(e, 0, "T1251") == [True]    # 選んだ自分がタップ
    assert _tapped(e, 0, "T001") == [False]    # 選んでいない自分は無事
    assert _tapped(e, 1, "T001") == [True]     # 2000 < 6000 でタップ
    assert _tapped(e, 1, "T1251") == [False]   # 同パワーはタップしない
    assert _tapped(e, 1, "T1250") == [False]   # 7000 > 6000 で無事


def _drive_to_next_turn(e, attack):
    """T1487 で攻撃する（attack=True）かせずに自分のターンを終え、
    相手のターンに入るまで進める。"""
    attacked = False
    for _ in range(400):
        if e.s.result is not None:
            return attacked
        d = e.advance()
        if d is None:
            return attacked
        if d["player"] == 1 and d["kind"] in ("main", "charge"):
            return attacked
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and attack and not attacked \
                and "attack:T1487:player" in keys:
            e.answer([keys.index("attack:T1487:player")])
            attacked = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] in ("choose_shields", "choose_cards",
                           "choose_breaker"):
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return attacked


def test_pilot569_win_when_tapped_and_hand10(rules):
    """クリーチャー面: 攻撃してタップした状態で手札10枚なら、
    自分のターンの終わりに勝つ。"""
    e = setup(rules,
              {"bz": ["T1487"], "hand": ["T001"] * 10,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    attacked = _drive_to_next_turn(e, attack=True)
    assert attacked
    assert e.s.result is not None
    assert e.s.result["winner"] == 0
    assert e.s.result["reason"] == "effect"


def test_pilot569_no_win_with_hand9(rules):
    """対照: 手札9枚ではタップしていても勝たない。"""
    e = setup(rules,
              {"bz": ["T1487"], "hand": ["T001"] * 9,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    attacked = _drive_to_next_turn(e, attack=True)
    assert attacked
    assert e.s.result is None


def test_pilot569_no_win_when_untapped(rules):
    """対照: 手札10枚でもタップしていなければ勝たない。"""
    e = setup(rules,
              {"bz": ["T1487"], "hand": ["T001"] * 10,
               "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    _drive_to_next_turn(e, attack=False)
    assert e.s.result is None
