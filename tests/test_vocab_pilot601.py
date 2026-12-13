"""語彙パイロット第601弾: civ_all_present
（バトルゾーンに5文明すべてのカードが揃っていることを
条件にする、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 条件「5文明すべてが揃っている」は civ_count 式
  （第79弾・第597弾）で {civ_count: {zone: bz,
  owner: any}} == 5。owner: any で両プレイヤーの
  バトルゾーンを横断する（バトルゾーンは共有
  ゾーンで、原文もどちらのカードか限定しない）。
- G・ゼロは free_if（dm23ex1-075 の確立形。
  free_if は cond を取り、cmp も書ける）。
- 破壊置換は kind: replace＋when {event: move,
  reason: destroy}＋ability の if（置換の諮問でも
  if が評価される。シャコガイルの先例）＋instead で
  move {ref: event.subject, to: hand,
  reason: return}（破壊→手札の置換は reason:
  return が確立形）。
- T1521 オファニス型: dmex08-252 と同形（partial の
  text は断片のため公式全文で補った）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1521 = ("G・ゼロ：バトルゾーンに５文明すべての"
             "カードが揃っていれば、このクリーチャーを"
             "コストを支払わずに召喚してもよい。"
             "自分のクリーチャーが破壊される時、"
             "バトルゾーンに５文明すべてのカードが"
             "揃っていれば、そのクリーチャーを墓地に"
             "置くかわりに自分の手札に戻す。")

_ALL5 = {"cmp": [{"civ_count": {"zone": "bz", "owner": "any"}},
                 "==", 5]}

FORM_1521 = {
    "id": "T1521", "name": "T1521 オファニス型",
    "types": ["creature"], "civs": ["light"], "cost": 5,
    "power": 5000, "races": ["エンジェル・コマンド"],
    "mana": 1, "free_if": dict(_ALL5), "text": TEXT_1521,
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

# 5文明の踏み台: 光 T004 / 水 T009 / 闇 T008 /
# 火 T005 / 自然 T001
FIVE = ["T004", "T009", "T008", "T005", "T001"]


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot601_parse_and_skeleton():
    d = find(PROTO, "T1521")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1521
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                  if e.s.cards[c].controller == p)


def _main_keys(rules, p0, p1):
    """自分の最初の main 決定のキー一覧を返す。"""
    e = setup(rules, p0, p1, filler="T001", deck_size=20)
    for _ in range(200):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0:
            return e, keys
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("自分の main に到達しなかった")


def test_pilot601_g_zero_free_summon_when_all_civs(rules):
    """5文明が揃えば（相手の場のカードも数える）
    マナなしで無料召喚できる。"""
    e, keys = _main_keys(
        rules,
        {"hand": ["T1521"], "bz": ["T004", "T001"],
         "shield": ["T001"] * 5},
        {"bz": ["T009", "T008", "T005"], "shield": ["T001"] * 5})
    assert "play:T1521:free" in keys
    # 実際に無料で出す
    for _ in range(400):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 1:
            break
        if d["kind"] == "main" and d["player"] == 0 \
                and "play:T1521:free" in keys:
            e.answer([keys.index("play:T1521:free")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert "T1521" in _defns(e, "bz", 0)


def test_pilot601_no_g_zero_with_four_civs(rules):
    """対照: 4文明では無料召喚の選択肢が出ない。
    main 決定自体を出すため、出せる T001 とマナを
    手札・マナに用意する（出せるカードが無いと
    main 決定は省略される）。"""
    _, keys = _main_keys(
        rules,
        {"hand": ["T1521", "T001"], "mana": ["T001", "T001"],
         "bz": ["T004", "T001"], "shield": ["T001"] * 5},
        {"bz": ["T009", "T008"], "shield": ["T001"] * 5})
    assert "play:T001" in keys
    assert "play:T1521:free" not in keys
    assert "play:T1521" not in keys


def _destroy_victim(rules, my_bz):
    """自分の T009 で攻撃してタップさせ、相手の
    T1518（13000）に攻撃させてバトルで破壊する。
    破壊（または置換）が解決した直後の決定で止めた
    局面を返す。犠牲役を T009 にするのは、自分の
    ターン開始ドロー（フィラー T001）と混ざらない
    ようにするため。"""
    e = setup(rules,
              {"bz": my_bz, "shield": ["T001"] * 5},
              {"bz": ["T1518"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    self_attacked = opp_attacked = replaced = False
    for _ in range(800):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if replaced:
            return e
        if opp_attacked and d["kind"] != "choose_replacement":
            # 置換の諮問が出なかった＝破壊がそのまま解決した
            return e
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
            replaced = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("破壊の解決に到達しなかった")


def test_pilot601_destroy_replaced_by_hand_when_all_civs(rules):
    """5文明が揃っていれば、自分のクリーチャーが
    破壊される時、墓地ではなく手札に戻る。"""
    e = _destroy_victim(rules, ["T1521"] + FIVE[1:])
    assert "T009" in _defns(e, "hand", 0)
    assert "T009" not in _defns(e, "graveyard", 0)
    assert "T009" not in _defns(e, "bz", 0)


def test_pilot601_no_replacement_with_four_civs(rules):
    """対照: 4文明では置換せず、T009 は墓地に置かれる。"""
    e = _destroy_victim(rules, ["T1521", "T009", "T008", "T001"])
    assert "T009" in _defns(e, "graveyard", 0)
    assert "T009" not in _defns(e, "hand", 0)
