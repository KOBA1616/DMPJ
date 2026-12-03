"""第531弾の実カード parse テスト: j_o_e 2件。

- dm25ex2-009 ドンドド・ドラ息子（T1415 と同形。新規登録。
  alias 2件: dmex02-036 / dmex08-084）
- promoy16-090 ドッカン！ ゴートッQ は dmex02-037 の同名別刷りとして
  source.aliases へ畳み込み（promoy16-030 の先例どおり）。

登録形は FORM_DONDO と一致すること（source を除く）。
"""

import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from tests._conv_cache import full_rules, find  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402

TABLES = load_tables()

ROOT = Path(__file__).resolve().parents[1]
CONV = ROOT / "data/cards/converted.yaml"
REJ = ROOT / "data/cards/raw/rejects.jsonl"

DONDO = "dm25ex2-009"
GOTQ = "dmex02-037"
R = full_rules()

FORM_DONDO = {
    "id": DONDO, "name": "ドンドド・ドラ息子",
    "types": ["creature"], "civs": ["fire"],
    "cost": 4, "power": 2000, "races": ["ジョーカーズ"], "mana": 1,
    "text": "自分の手札にある火のジョーカーズ・クリーチャーすべてに「J･O･E ２」を与える。 (「J･O･E ２」を持つクリーチャーを、コストを２少なくして召喚してもよい。こうして出したら、このターンの終わりに、それを自分の山札の下に置く。そうしたら、カードを１枚引く)\nこのクリーチャーが出た時、自分の山札の上から４枚を表向きにする。その中からジョーカーズ・カードを１枚、自分の手札に加えてもよい。その後、残りを好きな順序で山札の下に置く。",
    "abilities": [
        {"kind": "static",
         "affects": {"zone": "hand", "owner": "you",
                     "filter": {"types": ["creature"], "civs": ["fire"],
                                "race_has": "ジョーカーズ"}},
         "mod": {"opt_reduce": {"amount": 2, "then": "deck_bottom_draw"}}},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you", "from_top": 4,
                         "look": True, "count": "all"},
              "as": "pile"},
             {"op": "may",
              "body": [
                  {"op": "choose",
                   "select": {"ref": "pile",
                              "filter": {"race_has": "ジョーカーズ"},
                              "count": 1},
                   "as": "a"},
                  {"op": "move",
                   "select": {"ref": "a", "count": "all"},
                   "to": "hand", "reason": "return"}]},
             {"op": "move",
              "select": {"ref": "pile", "count": "all"},
              "to": "deck", "reason": "put"}]},
    ],
}


def _registered(cid):
    card = find(CONV, cid)
    assert card is not None, cid
    return card


def test_form_matches_registered():
    card = _registered(DONDO)
    got = {k: v for k, v in card.items() if k != "source"}
    assert got == FORM_DONDO
    assert card["source"]["official"] == DONDO
    assert set(card["source"].get("aliases", [])) == {
        "dmex02-036", "dmex08-084"}


def test_parse_card_ok():
    card = _registered(DONDO)
    parsed = parse_card({k: v for k, v in card.items()
                         if k != "source"}, TABLES)
    assert parsed.id == DONDO
    assert len(parsed.abilities) == 2


def test_alias_folded_into_canon():
    canon = _registered(GOTQ)
    assert "promoy16-090" in canon["source"].get("aliases", [])
    assert find(CONV, "promoy16-090") is None
    rej = REJ.read_text()
    assert "promoy16-090" not in rej
    assert "dm25ex2-009" not in rej


def test_real_dondo_grants_joe():
    """実カード: 場のドラ息子が手札の火ジョーカーズ
    （dm24ex3-tf43 花美師ハナコ、自身は J・O・E を持たない）に
    J・O・E を与える。"""
    e = scenario.build(R, {"p0": {
        "bz": [DONDO], "hand": ["dm24ex3-tf43"], "mana": ["T005"] * 5,
        "deck": ["T001"] * 10}, "p1": {}, "filler": "T001", "seed": 531})
    cid = next(c for c in e.zlist("hand", 0)
               if e.s.cards[c].defn == "dm24ex3-tf43")
    assert e.chars(cid)["opt_reduce"] == {"amount": 2,
                                          "then": "deck_bottom_draw"}
