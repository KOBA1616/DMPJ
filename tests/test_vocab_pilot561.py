"""語彙パイロット第561弾: deck_top_return（自分のクリーチャーを山札の
上へ退避させて即座に戻し、シールドをブレイクさせる）。

新規語彙は足さない: 「表向きのまま山札の上に置く」は move
{to: deck, position: top, face_up: true, reason: put} の確立形
（position: top は第290弾以前からの確立形、face_up は move の
既存フラグ）。「その後、それを山札の上からバトルゾーンに戻す」は
as 束縛した参照への move {select: {ref: moved}, to: bz, reason: put}。
「そのクリーチャーは相手のシールドを１つブレイクする」は
op break {player: opp, count: 1} の確立形。対象が１体も選べなかった
場合に後続が空転しないよう、戻し＋ブレイクは op if
{cmp: [{var: moved}, >, 0]} のガードに入れる（dmex07-044 と同型）。
戻ったクリーチャーは新規参入として扱われ、CIP が再誘発し
召喚酔いもする（ルールどおり）。
- T1474 テキサス型: dmrp02-029 テキサス・ストームと同形。
- T1475 CIP役: 退避→復帰で CIP が再誘発することを観察する踏み台。
"""
import os
from collections import Counter

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1474 = ("自分の進化ではないクリーチャーを１体、表向きのまま"
             "山札の上に置く。その後、それを山札の上からバトルゾーンに"
             "戻す。そのクリーチャーは、相手のシールドを１つブレイクする。")

FORM_1474 = {
    "id": "T1474", "name": "T1474 テキサス型",
    "types": ["spell"], "civs": ["zero"], "cost": 5,
    "races": ["ジョーカーズ"], "mana": 1,
    "spell": [
        {"op": "move",
         "select": {"zone": "bz", "owner": "you",
                    "filter": {"types": ["creature"],
                               "not_types": ["evolution"]},
                    "count": 1},
         "to": "deck", "reason": "put", "position": "top",
         "face_up": True, "as": "moved"},
        {"op": "if", "cond": {"cmp": [{"var": "moved"}, ">", 0]},
         "then": [
             {"op": "move", "select": {"ref": "moved"},
              "to": "bz", "reason": "put"},
             {"op": "break", "player": "opp", "count": 1}]}],
    "text": TEXT_1474,
}


def test_pilot561_parse_and_skeleton():
    d = find(PROTO, "T1474")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1474
    parse_card(d, TABLES)


def _defns(e, zone, p):
    return Counter(e.s.cards[c].defn for c in e.zlist(zone, p))


def _drive_spell(e):
    """T1474 を唱え、解決後の自分の攻撃決定まで進める。
    戻り値: (唱えたか, 山札上退避の候補 defn 列, 攻撃決定のキー列)。"""
    cast = False
    move_cands = None
    attack_keys = None
    for _ in range(200):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if cast and d["kind"] == "attack" and d["player"] == 0:
            attack_keys = keys
            break
        if not cast and d["kind"] == "main" and "play:T1474" in keys:
            e.answer([keys.index("play:T1474")])
            cast = True
        elif d["kind"] == "choose_shields":
            e.answer([0])                   # ブレイクするシールドを選ぶ
        elif d["kind"] == "choose_cards":
            bz = [i for i, o in enumerate(d["options"])
                  if o.get("cid") is not None
                  and e.s.cards[o["cid"]].zone == "bz"]
            if bz:
                move_cands = sorted(
                    e.s.cards[d["options"][i]["cid"]].defn for i in bz)
                pick = next(i for i in bz
                            if e.s.cards[d["options"][i]["cid"]].defn
                            == "T1475")
                e.answer([pick])
            else:
                e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return cast, move_cands, attack_keys


def test_pilot561_round_trip_and_break(rules):
    """非進化を退避→復帰させると CIP が再誘発し、相手シールドが割れる。"""
    e = setup(rules, {"bz": ["T1475", "T001", "T017"], "hand": ["T1474"],
                      "mana": ["T1474"] * 5, "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    cast, move_cands, attack_keys = _drive_spell(e)
    assert cast
    # 候補は非進化の2体だけ（進化 T017 は候補にならない。候補1枚なら
    # 決定自体が出ないため、観察できるよう非進化を2体置いている）
    assert move_cands == ["T001", "T1475"]
    assert len(e.zlist("shield", 1)) == 4
    assert len(e.zlist("hand", 1)) == 1     # 割れたシールドは相手の手札へ
    assert len(e.zlist("hand", 0)) == 1     # 復帰時の CIP で1枚引いた
    assert len(e.zlist("deck", 0)) == 19
    tops = _defns(e, "bz", 0)
    assert tops["T1475"] == 1 and tops["T001"] == 1 \
        and tops["T017"] == 1
    # 復帰した T1475 は召喚酔い（攻撃候補に出ない）。
    # 残りの T001・T017 は攻撃できる
    assert not any(k.startswith("attack:T1475") for k in attack_keys)
    assert any(k.startswith("attack:T001") for k in attack_keys)
    assert any(k.startswith("attack:T017") for k in attack_keys)


def test_pilot561_no_candidate_no_break(rules):
    """進化しかいなければ、退避も復帰もブレイクも起きない。"""
    e = setup(rules, {"bz": ["T017"], "hand": ["T1474"],
                      "mana": ["T1474"] * 5, "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5})
    cast, move_cands, attack_keys = _drive_spell(e)
    assert cast
    assert move_cands is None           # 退避の選択自体が出ない
    assert len(e.zlist("shield", 1)) == 5
    assert len(e.zlist("hand", 1)) == 0
    assert len(e.zlist("hand", 0)) == 0     # 呪文を唱えただけ
    assert _defns(e, "bz", 0)["T017"] == 1
