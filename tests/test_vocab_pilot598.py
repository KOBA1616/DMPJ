"""語彙パイロット第598弾: name_summon
（自分の山札またはマナゾーンから指定名のクリーチャーを
合計2体まで選び、バトルゾーンに出す、pure 1件）。

新規語彙なし。部品はすべて確立済み:
- 指定名のフィルタは filter {name: <文字列>}（完全一致。
  FILTER_KEYS の確立キー）。
- 複数ゾーンにまたがる選択は select の zone 配列
  （第547弾 multi_zone_selection で確立）。
- 山札からの選択は look: true（dm22ex2-058 の
  choose {zone: deck, look: true} と同形）、選んだ
  カードの移動は move {ref, count: all}、締めは
  op: shuffle（同カードと同形）。
- 「合計2体まで」は count: 2 + up_to: true。
- 「バトルゾーンに出す」は move reason: put（原文に
  召喚が無いため play_free でなく put）。
- T1518 ブブンド・タンク型: dmrp02-026 と同形。
踏み台: dmrp02-092 ドドンブブ（指定名の実カード。
実カードを使うため scenario.build を直接包む＝
第353・596弾の作法）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402

TABLES = load_tables()

TEXT_1518 = ("T・ブレイカー（このクリーチャーはシールドを"
             "３つブレイクする）このクリーチャーがバトルゾーンに"
             "出た時、自分の山札またはマナゾーンから"
             "《ドドンブブ》を合計２体まで選び、バトルゾーンに"
             "出す。その後、山札をシャッフルする。")

FORM_1518 = {
    "id": "T1518",
    "name": "T1518 ブブンド・タンク型",
    "types": ["creature"], "civs": ["nature"], "cost": 8,
    "power": 13000, "races": ["グランセクト"],
    "keywords": ["triple_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "choose",
              "select": {"zone": ["deck", "mana"], "owner": "you",
                         "look": True,
                         "filter": {"name": "ドドンブブ"},
                         "count": 2, "up_to": True},
              "as": "picks"},
             {"op": "move",
              "select": {"ref": "picks", "count": "all"},
              "to": "bz", "reason": "put"},
             {"op": "shuffle"},
         ]},
    ],
    "mana": 1,
    "text": TEXT_1518,
}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def test_pilot598_parse_and_skeleton():
    d = find(PROTO, "T1518")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1518
    parse_card(d, TABLES)


def _summon_and_choose(e, want_picks):
    """p0 のターン1に T1518 を召喚し、CIP の選択では
    ドドンブブ（dmrp02-092）を want_picks 体まで選び、
    相手の charge 決定まで進める。選んだ体数を返す。"""
    picked = 0
    for _ in range(900):
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge" and d["player"] == 1:
            return picked
        if d["kind"] == "main" and d["player"] == 0 \
                and "play:T1518" in keys:
            e.answer([keys.index("play:T1518")])
        elif d["kind"] == "choose_cards" and d["player"] == 0:
            # 合計2体までの選択は単一の複数選択決定で来る
            # （min 0 / max 2）。欲しい体数だけ一括で答える
            target = [i for i, o in enumerate(d["options"])
                      if o.get("cid") is not None
                      and e.s.cards[o["cid"]].defn == "dmrp02-092"]
            take = target[:max(0, want_picks - picked)]
            if take:
                e.answer(take)
                picked += len(take)
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("相手の charge に到達しなかった")


def _build(rules, p0):
    return scenario.build(rules, {"p0": p0,
                                  "p1": {"shield": ["T001"] * 5},
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _bz_defns(e, p=0):
    return [e.s.cards[c].defn for c in e.bz_tops(p)]


def test_pilot598_mixed_deck_and_mana(rules):
    """山札に1体・マナに1体のドドンブブを両方選んで
    出せる（合計2体）。"""
    e = _build(rules,
               {"hand": ["T1518"],
                "mana": ["dmrp02-092"] + ["T001"] * 7,
                "deck": ["dmrp02-092"],
                "shield": ["T001"] * 5})
    picked = _summon_and_choose(e, 2)
    assert picked == 2
    assert _bz_defns(e).count("dmrp02-092") == 2
    assert "dmrp02-092" not in [e.s.cards[c].defn
                                for c in e.zlist("mana", 0)]
    assert "dmrp02-092" not in [e.s.cards[c].defn
                                for c in e.zlist("deck", 0)]


def test_pilot598_deck_only(rules):
    """マナにドドンブブが無ければ山札からの1体だけ
    出る。"""
    e = _build(rules,
               {"hand": ["T1518"], "mana": ["T001"] * 8,
                "deck": ["dmrp02-092"],
                "shield": ["T001"] * 5})
    picked = _summon_and_choose(e, 2)
    assert picked == 1
    assert _bz_defns(e).count("dmrp02-092") == 1


def test_pilot598_none_available(rules):
    """ドドンブブが山札にもマナにも無ければ何も出ず、
    ゲームは進む（シャッフルだけが行われる）。"""
    e = _build(rules,
               {"hand": ["T1518"], "mana": ["T001"] * 8,
                "shield": ["T001"] * 5})
    picked = _summon_and_choose(e, 2)
    assert picked == 0
    assert _bz_defns(e) == ["T1518"]
