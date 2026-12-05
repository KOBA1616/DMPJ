"""語彙パイロット第586弾: same_power_destroy
（出したクリーチャーと同じパワーの相手のクリーチャーを
破壊する／唱えた呪文と同じコストの呪文を捨てさせる、
pure 1件）。

新語彙なし。部品はすべて確立済み:
- 「そのクリーチャーとパワーが同じ」は第585弾の同値対を
  パワー側に写したもの: フィルタの power_le / power_ge
  （FILTER_EXPR_KEYS で式値を取る）に {power_of: ent} を
  対に書く。出たクリーチャーは choose {ref: event.subject}
  で変数に束縛する（攻撃クリーチャーを atk に束縛して
  power_of で参照する登録先例と同形）。
- 「自分が唱えた呪文とコストが同じ呪文」は cast 誘発
  （dm22-036 の subject {owner: you, filter: {types:
  [spell]}}）＋ may [discard {zone: hand, owner: opp,
  look: true, filter: {types: [spell], cost_le/ge:
  {cost_of: event.subject}}}]（dm22-012 の may＋discard
  look 形に同値フィルタを足す）。cast では choose
  {ref: event.subject} の変数束縛が効かない（解決時に
  呪文が場を離れているため）ので、式の中で event.subject
  を直接参照する（_expr_refs の event.<キー> 参照）。
残っていた dm29-013 は power_of / cost_of の式をフィルタ
値に書けるようになる前に「同じパワーを参照する処理は
語彙が無い」とされたドリフト。partial の text は第1条項の
断片のみのため公式全文で補う。
- T1506 アウグスト型: dm29-013 と同形。
踏み台: T001（パワー2000）/ T068（パワー5000）/
T142（パワー13000）/ T006（コスト3の呪文）/
T003（コスト2の呪文）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1506 = ("このクリーチャーまたは自分の他のクリーチャーを"
             "バトルゾーンに出した時、そのクリーチャーと"
             "パワーが同じ相手のクリーチャーを１体破壊する。\n"
             "自分が呪文を唱えた時、相手の手札を見てその中から"
             "自分が唱えた呪文とコストが同じ呪文を１枚選んで"
             "もよい。相手はそれを捨てる。")

_EQ_ENT = {"power_of": "ent"}
_EQ_CS = {"cost_of": "event.subject"}

FORM_1506 = {
    "id": "T1506", "name": "T1506 アウグスト型",
    "types": ["creature"], "civs": ["darkness"], "cost": 6,
    "power": 5000, "races": ["ダークロード", "ナイト"],
    "mana": 1, "text": TEXT_1506,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"]}}},
         "effect": [
             {"op": "choose",
              "select": {"ref": "event.subject"}, "as": "ent"},
             {"op": "destroy",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"],
                                    "power_le": _EQ_ENT,
                                    "power_ge": _EQ_ENT},
                         "count": 1}}]},
        {"kind": "trigger",
         "when": {"event": "cast",
                  "subject": {"owner": "you",
                              "filter": {"types": ["spell"]}}},
         "effect": [
             {"op": "may", "body": [
                 {"op": "discard",
                  "select": {"zone": "hand", "owner": "opp",
                             "look": True,
                             "filter": {"types": ["spell"],
                                        "cost_le": _EQ_CS,
                                        "cost_ge": _EQ_CS},
                             "count": 1}}]}]}],
}


def test_pilot586_parse_and_skeleton():
    d = find(PROTO, "T1506")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1506
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _drive(e, play_key=None, accept=True):
    """play_key のカードを出し、相手の charge 決定
    （自分のターン終了）まで進める。戻り値: may の提示回数。"""
    prompts = 0
    played = False
    for _ in range(600):
        d = e.advance()
        assert d is not None
        if d["kind"] == "charge" and d["player"] == 1:
            return prompts
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0 and not played \
                and play_key is not None and play_key in keys:
            e.answer([keys.index(play_key)])
            played = True
        elif d["kind"] == "yes_no" and d["player"] == 0:
            prompts += 1
            want = "yes" if accept else "no"
            e.answer([keys.index(want)] if want in keys else [0])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def test_pilot586_destroy_same_power_on_self_entry(rules):
    """T1506（パワー5000）が出ると、同じパワー5000の相手の
    T068 だけが破壊される（2000 と 13000 は残る）。"""
    e = setup(rules,
              {"hand": ["T1506"],
               "mana": ["T1506", "T001", "T001", "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T068", "T142", "T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, play_key="play:T1506")
    assert _defns(e, "bz", 1) == ["T001", "T142"]
    assert _defns(e, "graveyard", 1) == ["T068"]


def test_pilot586_destroy_same_power_on_other_entry(rules):
    """自分の他のクリーチャー（T001、パワー2000）が出た時も
    誘発し、同じパワー2000の相手の T001 が破壊される。"""
    e = setup(rules,
              {"hand": ["T001"], "bz": ["T1506"],
               "mana": ["T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T001", "T142"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, play_key="play:T001")
    assert _defns(e, "bz", 1) == ["T142"]
    assert _defns(e, "graveyard", 1) == ["T001"]


def test_pilot586_no_destroy_without_match(rules):
    """対照: 同じパワーの相手クリーチャーがいなければ
    何も破壊されない。"""
    e = setup(rules,
              {"hand": ["T1506"],
               "mana": ["T1506", "T001", "T001", "T001", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T142"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    _drive(e, play_key="play:T1506")
    assert _defns(e, "bz", 1) == ["T142"]
    assert _defns(e, "graveyard", 1) == []


def test_pilot586_discard_same_cost_spell(rules):
    """コスト3の T006 を唱えると、相手の手札から同じ
    コスト3の呪文 T006 だけが捨てられる（コスト2の
    T003 は残る）。"""
    e = setup(rules,
              {"hand": ["T006"], "bz": ["T1506"],
               "mana": ["T006", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"hand": ["T006", "T003"], "bz": ["T142"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    prompts = _drive(e, play_key="play:T006")
    assert prompts == 1
    # 相手の手札: 残った T003＋ターン開始ドローの T001
    assert _defns(e, "hand", 1) == ["T001", "T003"]
    assert _defns(e, "graveyard", 1) == ["T006"]


def test_pilot586_decline_discard(rules):
    """対照: may を断れば相手の手札は減らない。"""
    e = setup(rules,
              {"hand": ["T006"], "bz": ["T1506"],
               "mana": ["T006", "T001", "T001"],
               "shield": ["T001"] * 5},
              {"hand": ["T006", "T003"], "bz": ["T142"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    prompts = _drive(e, play_key="play:T006", accept=False)
    assert prompts == 1
    assert _defns(e, "hand", 1) == ["T001", "T003", "T006"]
    assert _defns(e, "graveyard", 1) == []
