"""語彙パイロット第588弾: compare_cost_to_chosen
（選んだクリーチャーよりコストが小さいクリーチャーを
マナゾーンから出す、pure 1件）。

新語彙なし。部品はすべて確立済み:
- 対象は choose {zone: bz, owner: opp, filter: {types:
  [creature]}, count: 1} as chosen で束縛し、move
  {ref: chosen, to: mana, reason: put} で持ち主の
  マナゾーンに置く。
- 「そのクリーチャーよりコストが小さい」は第117弾
  cost_lt_count の確立形: フィルタの cost_le に
  {sum: [{cost_of: chosen}, -1]} の式を書く
  （第585・586弾の同値対と同じく、フィルタ値は
  FILTER_EXPR_KEYS で式を取る）。マナから出すのは
  move reason: put（召喚ではない）。
残っていた dmex15-b031 の呪文面は「選んだクリーチャー
とのコスト比較を式で表せない」とされたドリフトで、
cost_of を式値に書けるようになったことで正確に
表せる。クリーチャー面の破壊置換は partial 構築済み
（kind: replace の確立形）。
- T1508 ギガマンティス型: dmex15-b031 と同形。
踏み台: T001（コスト2）/ T068（コスト3）/
T1010（自然・コスト2・ジャイアント・インセクト）/
T1507（第587弾の破壊呪文。置換の検証に使う）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1508 = ("T1508 ギガマンティス型: 進化：ジャイアント・"
             "インセクト１体の上に置く。 / 自分の自然の"
             "クリーチャーが破壊される時、墓地に置くかわりに"
             "マナゾーンに置く。 ／ 「虫虫大行進!!」型: "
             "S・トリガー / 相手のクリーチャーを１体選び、"
             "持ち主のマナゾーンに置く。そのクリーチャーより"
             "コストが小さいジャイアント・インセクトを１体、"
             "自分のマナゾーンから出す。")

FORM_1508 = {
    "id": "T1508", "name": "T1508 ギガマンティス型 /「虫虫大行進!!」型",
    "faces": [
        {"name": "T1508 ギガマンティス型",
         "types": ["creature", "evolution"], "civs": ["nature"],
         "cost": 4, "power": 5000, "races": ["ジャイアント・インセクト"],
         "evolve_from": {"races": ["ジャイアント・インセクト"]},
         "abilities": [
             {"kind": "replace",
              "when": {"event": "move", "from": "bz", "to": "graveyard",
                       "reason": "destroy",
                       "subject": {"owner": "you",
                                   "filter": {"types": ["creature"],
                                              "civs": ["nature"]}}},
              "instead": [
                  {"op": "move", "select": {"ref": "event.subject"},
                   "to": "mana", "reason": "put"}]}]},
        {"name": "「虫虫大行進!!」型",
         "types": ["spell"], "civs": ["nature"], "cost": 7,
         "keywords": ["s_trigger"],
         "spell": [
             {"op": "choose",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]}, "count": 1},
              "as": "chosen"},
             {"op": "move", "select": {"ref": "chosen"},
              "to": "mana", "reason": "put"},
             {"op": "choose",
              "select": {"zone": "mana", "owner": "you",
                         "filter": {"types": ["creature"],
                                    "races": ["ジャイアント・インセクト"],
                                    "cost_le": {"sum": [{"cost_of": "chosen"},
                                                         -1]}},
                         "count": 1},
              "as": "out"},
             {"op": "move", "select": {"ref": "out"},
              "to": "bz", "reason": "put"}]}],
    "mana": 1, "text": TEXT_1508,
}


def test_pilot588_parse_and_skeleton():
    d = find(PROTO, "T1508")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1508
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive(e, play_key, player=0, pick=None):
    """player の main で play_key を使い、相手の charge
    決定（自分のターン終了）まで進める。pick を渡すと、
    選択肢にその文字列を含むキーがあればそれを選ぶ。"""
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1 - player and played:
            return
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == player and not played \
                and play_key in keys:
            e.answer([keys.index(play_key)])
            played = True
        elif pick is not None \
                and any(pick in k for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if pick in k)])
        elif d["kind"] == "yes_no" and d["player"] == player:
            e.answer([keys.index("yes")] if "yes" in keys else [0])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))


def test_pilot588_spell_face_puts_smaller_insect(rules):
    """呪文面: 相手の T068（コスト3）を持ち主のマナに置き、
    それより小さい T1010（コスト2・ジャイアント・
    インセクト）を自分のマナから出す。"""
    e = setup(rules,
              {"hand": ["T1508"],
               "mana": ["T1508", "T1010", "T001", "T001", "T001",
                        "T001", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T068"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, "play:T1508:1")
    assert _defns(e, "mana", 1) == ["T068"]
    assert _defns(e, "bz", 1) == []
    assert _defns(e, "bz", 0) == ["T1010"]
    assert "T1010" not in _defns(e, "mana", 0)


def test_pilot588_no_put_when_not_smaller(rules):
    """対照: 対象 T001（コスト2）より小さい昆虫は
    T1010（コスト2）では条件を満たさず出ない。
    対象は持ち主のマナに置かれる。"""
    e = setup(rules,
              {"hand": ["T1508"],
               "mana": ["T1508", "T1010", "T001", "T001", "T001",
                        "T001", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, "play:T1508:1")
    assert _defns(e, "mana", 1) == ["T001"]
    assert _defns(e, "bz", 0) == []
    assert "T1010" in _defns(e, "mana", 0)


def test_pilot588_no_put_without_insect_in_mana(rules):
    """対照: マナにジャイアント・インセクトがいなければ
    何も出ない（対象は持ち主のマナに置かれる）。"""
    e = setup(rules,
              {"hand": ["T1508"],
               "mana": ["T1508", "T001", "T001", "T001", "T001",
                        "T001", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T068"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, "play:T1508:1")
    assert _defns(e, "mana", 1) == ["T068"]
    assert _defns(e, "bz", 0) == []


def test_pilot588_creature_face_replaces_destroy_with_mana(rules):
    """クリーチャー面: 自分の自然のクリーチャー T1010 が
    相手の T1507 で破壊される時、墓地ではなく自分の
    マナゾーンに置かれる。"""
    e = setup(rules,
              {"bz": ["T1508", "T1010"], "shield": ["T001"] * 5},
              {"hand": ["T1507"],
               "mana": ["T1507", "T1507", "T1507", "T1507"],
               "shield": ["T001"] * 5},
              filler="T142", deck_size=20)
    _drive(e, "play:T1507", player=1, pick="T1010")
    assert "T1010" in _defns(e, "mana", 0)
    assert "T1010" not in _defns(e, "graveyard", 0)
    assert "T1010" not in _defns(e, "bz", 0)
