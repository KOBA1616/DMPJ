"""語彙パイロット第487弾: name_or_filter
（名前の OR フィルタ、pure 2件全件）—
ドリフト（filter の any_of に name_has を
並べる確立形＋山札サーチの確立形）。

gap 名 name_or_filter と partial の注記
「名前の OR フィルタを表す語彙が無い」は
古い記録で、部品はすべて確立済みだった:
- 名前の OR は filter の any_of に
  {name_has: X} を並べて受ける（any_of は
  種族 OR 等で確立済み。登録済み
  dmc61-025 の any_of 先例）。
- 「手札からコストを支払わずに使う」は
  may [play_free {select: {zone: hand,
  owner: you, filter: ..., count: 1}}]
  の確立形。
- チャル名人の「自分の山札を見る」は
  山札サーチ choose {zone: deck, owner:
  you, look: true, ...} の確立形
  （dm22ex2-058 先例）。「好きな数」は
  count: all ＋ up_to: true（defs が
  明示的に許す形）で受け、手札側も同形の
  choose ＋ move {to: bz, reason: put}。
  シャッフルは op: shuffle。

対象は pure 2件全件:
- dmex08-225 東京ミステリーサーカスからの
  挑戦状（proto T1332 型、alias 無し）
- dmex08-229 出前百丁 チャル名人
  （proto T1333 型、alias dmrp05-001 は
  独立行なし）
対象・alias とも real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録
（選定段階で実測）。

センサス（rejects 1,800件）: pure 1,654件
/ multi 128件 / 空 gaps 18件。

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

NAME_OR = {"any_of": [{"name_has": "ミステリー"},
                      {"name_has": "ナゾ"},
                      {"name_has": "謎"},
                      {"name_has": "クエスチョン"}]}
KAN_FILTER = {"types": ["creature"], "name_has": "漢"}

FORM_CHOSENJO = {
    "id": "dmex08-225",
    "name": "東京ミステリーサーカスからの挑戦状",
    "types": ["spell"],
    "civs": [],
    "cost": 5, "mana": 1,
    "text": ("S・トリガー\n名前に《ミステリー》、《ナゾ》、"
             "《謎》または《クエスチョン》とあるカードを"
             "１枚、自分の手札からコストを支払わずに"
             "使ってもよい。"),
    "keywords": ["s_trigger"],
    "spell": [
        {"op": "may", "body": [
            {"op": "play_free",
             "select": {"zone": "hand", "owner": "you",
                        "filter": NAME_OR, "count": 1}}]}]}

FORM_CHARU = {
    "id": "dmex08-229", "name": "出前百丁 チャル名人",
    "types": ["creature"],
    "civs": [],
    "cost": 9, "power": 4000,
    "races": ["ジョーカーズ"],
    "mana": 1,
    "text": ("このクリーチャーがバトルゾーンに出た時、自分の"
             "山札を見る。自分の山札と手札から《漢》と名前に"
             "あるクリーチャーを好きな数バトルゾーンに出す。"
             "その後、自分の山札をシャッフルする。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": "deck", "owner": "you",
                         "look": True, "filter": KAN_FILTER,
                         "count": "all", "up_to": True},
              "as": "picks"},
             {"op": "move",
              "select": {"ref": "picks", "count": "all"},
              "to": "bz", "reason": "put"},
             {"op": "choose",
              "select": {"zone": "hand", "owner": "you",
                         "filter": KAN_FILTER,
                         "count": "all", "up_to": True},
              "as": "picks2"},
             {"op": "move",
              "select": {"ref": "picks2", "count": "all"},
              "to": "bz", "reason": "put"},
             {"op": "shuffle"}]}]}

FORMS = {"dmex08-225": FORM_CHOSENJO,
         "dmex08-229": FORM_CHARU}
PROTO_OF = {"dmex08-225": "T1332",
            "dmex08-229": "T1333"}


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

def test_pilot487_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords",
                  "abilities", "spell"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]
        if "spell" in form:
            assert d.spell == form["spell"]


def test_pilot487_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        if "abilities" in form:
            assert d.abilities[-len(form["abilities"]):] == \
                form["abilities"]
        if "spell" in form:
            assert d.spell == form["spell"]


def test_pilot487_invalid_forms():
    bad = copy.deepcopy(FORM_CHOSENJO)
    bad["spell"][0]["body"][0]["select"]["zone"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_CHARU)
    bad["abilities"][0]["effect"][0]["select"]["bogus_key"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _drive(e, play=None, stop=None, limit=1200, pick_defn=None):
    """play を実行し、choose_cards では pick_defn の
    カードを（あれば全部、無ければ最低数）選び、
    yes は yes で答えながら stop(e) まで進める。"""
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
        elif kind == "choose_cards" and pick_defn:
            idx = [i for i, o in enumerate(d["options"])
                   if "cid" in o
                   and e.s.cards[o["cid"]].defn == pick_defn]
            if idx:
                mx = d.get("max")
                e.answer(idx if mx is None else idx[:mx])
            else:
                e.answer(list(range(d.get("min", 0))))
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


def test_pilot487_chosenjo_plays_creature_free(rules):
    """挑戦状型: 手札の《ミステリー》名
    クリーチャー T401 をコストを支払わずに
    使う（＝召喚する）。対象外の T001 は
    使えない。"""
    e = _build(rules,
               {"hand": ["T1332", "T401", "T001"],
                "mana": ["T001"] * 5,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1332", pick_defn="T401",
           stop=lambda e: "T401" in _defns(e, "bz", 0))
    assert "T401" in _defns(e, "bz", 0)
    assert "T001" in _defns(e, "hand", 0)   # 対象外は残る
    assert "T1332" in _defns(e, "graveyard", 0)


def test_pilot487_chosenjo_plays_spell_free(rules):
    """挑戦状型: 手札の《謎》名呪文 T1335 を
    コストを支払わずに唱える（１ドローして
    墓地へ）。"""
    e = _build(rules,
               {"hand": ["T1332", "T1335"],
                "mana": ["T001"] * 5,
                "deck": ["T001"] * 10},
               {"deck": ["T001"] * 15})
    hand0 = len(e.zlist("hand", 0))
    _drive(e, play="T1332", pick_defn="T1335",
           stop=lambda e: "T1335" in _defns(e, "graveyard", 0))
    assert "T1335" in _defns(e, "graveyard", 0)
    # 挑戦状と T1335 が手札を離れ、ドローで１枚増える
    assert len(e.zlist("hand", 0)) == hand0 - 1


def test_pilot487_charu_puts_all_kan(rules):
    """チャル名人型: 山札の《漢》名 T1334 を
    ２枚、手札の T1334 を１枚、すべて
    バトルゾーンに出す。対象外の T001 は
    山札に残る。"""
    e = _build(rules,
               {"hand": ["T1333", "T1334"],
                "mana": ["T001"] * 9,
                "deck": ["T1334", "T001", "T1334"]},
               {"deck": ["T001"] * 15})
    _drive(e, play="T1333", pick_defn="T1334",
           stop=lambda e: _defns(e, "bz", 0).count("T1334") >= 3)
    bz = _defns(e, "bz", 0)
    assert bz.count("T1334") == 3
    assert "T1333" in bz
    assert "T1334" not in _defns(e, "hand", 0)
    assert "T1334" not in _defns(e, "deck", 0)
    assert "T001" in _defns(e, "deck", 0)
