"""第601弾の実カード parse テスト: dmex08-252
五連の精霊オファニス（civ_all_present、pure 1件。
aliases: dm16-s01 / dmx19-s12）。

登録形の照合（source を除く完全一致）と、実カードでの
再確認（G・ゼロ無料召喚／破壊の手札置換）。
proto 側の検証は test_vocab_pilot601.py。
"""
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
CID = "dmex08-252"

TEXT = ("G・ゼロ：バトルゾーンに５文明すべての"
        "カードが揃っていれば、このクリーチャーを"
        "コストを支払わずに召喚してもよい。\n"
        "自分のクリーチャーが破壊される時、"
        "バトルゾーンに５文明すべてのカードが"
        "揃っていれば、そのクリーチャーを墓地に"
        "置くかわりに自分の手札に戻す。")

_ALL5 = {"cmp": [{"civ_count": {"zone": "bz", "owner": "any"}},
                 "==", 5]}

FORM = {
    "id": CID, "name": "五連の精霊オファニス",
    "types": ["creature"], "civs": ["light"], "cost": 5,
    "power": 5000, "races": ["エンジェル・コマンド"],
    "mana": 1, "free_if": dict(_ALL5), "text": TEXT,
    "abilities": [
        {"kind": "replace",
         "when": {"event": "move", "from": "bz",
                  "to": "graveyard", "reason": "destroy",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"]}}},
         "if": dict(_ALL5),
         "instead": [{"op": "move",
                      "select": {"ref": "event.subject"},
                      "to": "hand", "reason": "return"}]}],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_dmex08_252_form():
    d = find(CONV, CID)
    assert {k: v for k, v in d.items() if k != "source"} == FORM
    parse_card(d, TABLES)
    assert d["source"]["aliases"] == ["dm16-s01", "dmx19-s12"]


def test_dmex08_252_not_registered_elsewhere():
    for name in ("real.yaml", "real_vocab.yaml", "real_zone.yaml"):
        assert find(ROOT / "data" / "cards" / name, CID) is None


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def test_dmex08_252_g_zero_free_summon(rules):
    """実カード: 5文明が揃えばマナなしで無料召喚できる。"""
    e = setup(rules,
              {"hand": [CID], "bz": ["T004", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T009", "T008", "T005"],
               "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    for _ in range(400):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 1:
            break
        if d["kind"] == "main" and d["player"] == 0 \
                and f"play:{CID}:free" in keys:
            e.answer([keys.index(f"play:{CID}:free")])
            played = True
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played
    assert CID in _defns(e, "bz", 0)


def test_dmex08_252_destroy_replaced_by_hand(rules):
    """実カード: 5文明が揃っていれば、自分の
    クリーチャーがバトルで破壊される時、手札に戻る。"""
    e = setup(rules,
              {"bz": [CID, "T009", "T008", "T005", "T001"],
               "shield": ["T001"] * 5},
              {"bz": ["T1518"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    # 置換は単一候補・必須のため諮問は出ず自動で適用される
    self_attacked = opp_attacked = False
    for _ in range(800):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if opp_attacked and d["kind"] != "choose_replacement":
            break
        if d["kind"] == "attack" and d["player"] == 0 \
                and not self_attacked \
                and "attack:T009:player" in keys:
            e.answer([keys.index("attack:T009:player")])
            self_attacked = True
        elif d["kind"] == "attack" and d["player"] == 1 \
                and self_attacked and not opp_attacked \
                and "attack:T1518:T009" in keys:
            e.answer([keys.index("attack:T1518:T009")])
            opp_attacked = True
        elif d["kind"] == "choose_replacement":
            idx = [i for i, k in enumerate(keys)
                   if k.startswith("replace:")]
            assert idx, keys
            e.answer(idx[:1])
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert self_attacked and opp_attacked
    assert "T009" in _defns(e, "hand", 0)
    assert "T009" not in _defns(e, "graveyard", 0)
