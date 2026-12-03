"""語彙パイロット第486弾: category_selection
（山札の上から見て、カテゴリごとに１枚ずつ
手札に加える、pure 2件全件）— ドリフト
（カテゴリごとの if {exists} ＋ may [move]
への分解）。

gap 名 category_selection と partial の注記
「カテゴリ別選択を表す語彙が無い」は古い
記録で、部品はすべて確立済みだった:
- 山札の上からの束縛は choose {select:
  {zone: deck, owner: you, from_top: N,
  look: true, count: all}, as: pile}。
- 「カテゴリごとに１枚ずつ」はカテゴリ
  ごとの if {exists: {ref: pile, zone: deck,
  filter: ...}} → may [move {select:
  {ref: pile, zone: deck, filter: ...,
  count: 1}, to: hand}] への分解（第480弾
  per_civilization_selection の文明ごとの
  if/may/play_free 分解と同型。本弾は出す
  のではなく手札に加えるので move）。
  ドラゴンは race_has、ドラゴン以外の
  クリーチャーは not_race_has（第81弾）、
  城は types の g_castle（第176弾の型印）。
- 残りは move {select: {ref: pile, zone:
  deck, count: all}, to: deck, position:
  bottom, order: choose}（第480弾と同形）。
過去の見送り記録（第379・455弾系:「複合
条項・新機構が残る」）は、第480弾で同型の
分解が確立したことで覆る。

対象は pure 2件全件:
- dmx17-031 龍素遊戯（proto T1330 型、
  alias 無し）
- dmx22a-043 フォーチュン・スロット
  （proto T1331 型、alias dm31-043 /
  dmx14-070 は独立行なし）
対象・alias とも real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録
（選定段階で実測）。

センサス（rejects 1,802件）: pure 1,656件
（939家族）/ multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の
作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()


def _cat_ops(cats, n):
    ops = [{"op": "choose",
            "select": {"zone": "deck", "owner": "you",
                       "from_top": n, "look": True,
                       "count": "all"},
            "as": "pile"}]
    for f in cats:
        ops.append(
            {"op": "if",
             "cond": {"exists": {"ref": "pile", "zone": "deck",
                                 "filter": f}},
             "then": [{"op": "may", "body": [
                 {"op": "move",
                  "select": {"ref": "pile", "zone": "deck",
                             "filter": f, "count": 1},
                  "to": "hand", "reason": "put"}]}]})
    ops.append({"op": "move",
                "select": {"ref": "pile", "zone": "deck",
                           "count": "all"},
                "to": "deck", "reason": "put",
                "position": "bottom", "order": "choose"})
    return ops


FORM_RYUSO = {
    "id": "dmx17-031", "name": "龍素遊戯",
    "types": ["spell"],
    "civs": ["water"],
    "cost": 4, "mana": 1,
    "text": ("S・トリガー（この呪文をシールドゾーンから手札に"
             "加える時、コストを支払わずにすぐ唱えてもよい）"
             "自分の山札の上から３枚をすべてのプレイヤーに"
             "見せる。その中からドラゴン、ドラゴン以外の"
             "クリーチャー、または呪文をそれぞれ１枚ずつ、"
             "好きな組み合わせで自分の手札に加えてもよい。"
             "その後、残りのカードを好きな順序で自分の山札の"
             "一番下に置く。"),
    "keywords": ["s_trigger"],
    "spell": _cat_ops([{"race_has": "ドラゴン"},
                       {"types": ["creature"],
                        "not_race_has": "ドラゴン"},
                       {"types": ["spell"]}], 3)}

FORM_FORTUNE = {
    "id": "dmx22a-043", "name": "フォーチュン・スロット",
    "types": ["spell"],
    "civs": ["water"],
    "cost": 4, "mana": 1,
    "text": ("S・トリガー（この呪文をシールドゾーンから手札に"
             "加える時、コストを支払わずにすぐ唱えてもよい）"
             "自分の山札の上から４枚を表向きにする。その中から、"
             "クリーチャーを１体、呪文を１枚、クロスギアを"
             "１枚、城を１枚、手札に加えてもよい。残りを好きな"
             "順序で自分の山札の一番下に置く。"),
    "keywords": ["s_trigger"],
    "spell": _cat_ops([{"types": ["creature"]},
                       {"types": ["spell"]},
                       {"types": ["cross_gear"]},
                       {"types": ["g_castle"]}], 4)}

FORMS = {"dmx17-031": FORM_RYUSO,
         "dmx22a-043": FORM_FORTUNE}
PROTO_OF = {"dmx17-031": "T1330",
            "dmx22a-043": "T1331"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _defns(e, zone, p=0):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


# ---------- parse / validation ----------

def test_pilot486_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost",
                  "mana", "text", "keywords", "spell"):
            assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.spell == form["spell"]


def test_pilot486_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.spell == form["spell"]


def test_pilot486_invalid_forms():
    bad = copy.deepcopy(FORM_RYUSO)
    bad["spell"][0]["select"]["zone"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_FORTUNE)
    bad["spell"][1]["cond"]["exists"]["filter"]["bogus_key"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _drive(e, play=None, stop=None, limit=1200):
    played = False
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            return
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if play and not played and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            played = True
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            return
    raise AssertionError("limit reached")


def test_pilot486_ryuso_all_categories(rules):
    """龍素遊戯型: 山札上３枚（ドラゴン T329 /
    非ドラゴン・クリーチャー T001 / 呪文
    T006）をそれぞれ１枚ずつ手札に加える。"""
    e = _build(rules,
               {"hand": ["T1330"],
                "mana": ["T153"] + ["T001"] * 3,
                "deck": ["T329", "T001", "T006"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1330",
           stop=lambda e: all(x in _defns(e, "hand", 0)
                              for x in ("T329", "T001", "T006")))
    hand = _defns(e, "hand", 0)
    for dn in ("T329", "T001", "T006"):
        assert dn in hand, dn
    assert "T1330" in _defns(e, "graveyard", 0)  # 唱えた呪文


def test_pilot486_ryuso_rest_to_bottom(rules):
    """龍素遊戯型: 対象外のクロスギア T656 は
    手札に加わらず、山札の一番下へ。"""
    e = _build(rules,
               {"hand": ["T1330"],
                "mana": ["T153"] + ["T001"] * 3,
                "deck": ["T656", "T329", "T006"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1330",
           stop=lambda e: "T329" in _defns(e, "hand", 0)
           and "T006" in _defns(e, "hand", 0)
           and "T1330" in _defns(e, "graveyard", 0))
    assert "T656" not in _defns(e, "hand", 0)
    deck = _defns(e, "deck", 0)
    assert deck[-1] == "T656"   # 残りは山札の一番下


def test_pilot486_fortune_all_categories(rules):
    """フォーチュン型: 山札上４枚（クリーチャー
    T001 / 呪文 T006 / クロスギア T656 /
    城 T1020）をそれぞれ１枚ずつ手札へ。"""
    e = _build(rules,
               {"hand": ["T1331"],
                "mana": ["T153"] + ["T001"] * 3,
                "deck": ["T001", "T006", "T656", "T1020"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1331",
           stop=lambda e: all(x in _defns(e, "hand", 0)
                              for x in ("T006", "T656", "T1020")))
    hand = _defns(e, "hand", 0)
    for dn in ("T001", "T006", "T656", "T1020"):
        assert dn in hand, dn


def test_pilot486_fortune_one_per_category(rules):
    """フォーチュン型: クリーチャーが２枚あっても
    手札に加わるのは１体だけ。もう１体は残り
    として山札の一番下へ。"""
    e = _build(rules,
               {"hand": ["T1331"],
                "mana": ["T153"] + ["T001"] * 3,
                "deck": ["T005", "T001", "T006", "T656"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1331",
           stop=lambda e: "T006" in _defns(e, "hand", 0)
           and "T656" in _defns(e, "hand", 0)
           and "T1331" in _defns(e, "graveyard", 0))
    hand = _defns(e, "hand", 0)
    assert ("T005" in hand) != ("T001" in hand)  # どちらか１体
    deck = _defns(e, "deck", 0)
    rest = "T001" if "T005" in hand else "T005"
    assert deck[-1] == rest
