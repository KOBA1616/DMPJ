# -*- coding: utf-8 -*-
"""第664弾: dm10-016《バトル・コロシアム》（tap_all_except_chosen）。

光・コスト2の呪文:
「各プレイヤーは、バトルゾーンにある自分自身のクリーチャーを１体ずつ選ぶ。
その後、バトルゾーンにあるその他のクリーチャーをすべてタップする。」

要点（第664弾。新語彙なし）:
- 「選んだもの以外すべて」は既存の ``select`` の ``exclude``（第341弾。
  dm24bd6-003「選ばれなかったクリーチャーをすべて破壊する」の先例）で表す。
- 各プレイヤーの選択は ``op: choose`` 2回（2回目は ``chooser: opp`` で相手に
  委譲。dm24bd6-003 と同型）で変数 keep_you／keep_opp に束縛し、
  ``op: tap`` の select（``count: all``、``owner: any``）から
  ``exclude: [{ref: keep_you}, {ref: keep_opp}]`` で引く。
- 選ぶクリーチャーがいないプレイヤーの choose は候補0で決定を出さず
  空束縛になる（select の mx == 0 の早期 return）。
- 候補1枚だけの選択も決定が出ず自動適用される（第660弾の教訓）。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent

TABLES = load_tables()

FORM_1594 = {
    "id": "T1594", "name": "バトル・コロシアム型",
    "types": ["spell"], "civs": ["light"],
    "cost": 2, "mana": 1,
    "text": ("各プレイヤーは、バトルゾーンにある自分自身のクリーチャーを１体ずつ選ぶ。"
             "その後、バトルゾーンにあるその他のクリーチャーをすべてタップする。"),
    "spell": [
        {"op": "choose",
         "select": {"zone": "bz", "owner": "you",
                    "filter": {"types": ["creature"]}, "count": 1},
         "as": "keep_you"},
        {"op": "choose",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]}, "count": 1,
                    "chooser": "opp"},
         "as": "keep_opp"},
        {"op": "tap",
         "select": {"zone": "bz", "owner": "any",
                    "filter": {"types": ["creature"]}, "count": "all",
                    "exclude": [{"ref": "keep_you"}, {"ref": "keep_opp"}]}},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot664_parse_and_skeleton():
    d = find(PROTO, "T1594")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1594
    parse_card(d, TABLES)


def test_pilot664_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1594)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot664_invalid_forms():
    bad = copy.deepcopy(FORM_1594)
    bad["spell"][2]["select"]["exclude"] = "nonsense"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _tapped(e, zone, p):
    # bz は共有ゾーンのため zlist("bz", p) は両プレイヤー分を返す。
    # プレイヤー別の bz トップは bz_tops(p) で取る（第660弾の教訓）。
    return {e.s.cards[c].defn: bool(e.s.cards[c].tapped)
            for c in e.bz_tops(p)}


def _run(rules, p1_bz):
    """ターン1に T1594 を唱える。自分は T004 を残し、相手は T015 を残す。
    照合点は自分のターン1の攻撃決定（唱えた直後）。
    p1_bz が空の場合は相手の choose は決定を出さない。
    """
    e = setup(rules,
              {"hand": ["T1594"], "mana": ["T004", "T015"],
               "bz": ["T004", "T015"], "shield": ["T001"] * 5},
              {"bz": list(p1_bz), "mana": ["T001"] * 5, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    st = {"cast": False, "kept_you": False, "kept_opp": False,
          "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 0:
            if not st["cast"] and "play:T1594" in keys:
                e.answer([keys.index("play:T1594")])
                st["cast"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards" and d["player"] == 0:
            hit = [i for i, k in enumerate(keys) if "T004" in k]
            assert hit, f"自分の T004 が選択肢に無い: {keys}"
            e.answer([hit[0]])
            st["kept_you"] = True
        elif kind == "choose_cards" and d["player"] == 1:
            hit = [i for i, k in enumerate(keys) if "T015" in k]
            assert hit, f"相手の T015 が選択肢に無い: {keys}"
            e.answer([hit[0]])
            st["kept_opp"] = True
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 1 and st["cast"] and not st["checked"]:
                mine = _tapped(e, "bz", 0)
                assert mine == {"T004": False, "T015": True}, mine
                theirs = _tapped(e, "bz", 1)
                if p1_bz:
                    assert theirs == {"T004": True, "T015": False}, theirs
                    assert st["kept_opp"], "相手の選択が起きていない"
                else:
                    assert theirs == {}, theirs
                assert st["kept_you"], "自分の選択が起きていない"
                st["checked"] = True
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif kind == "choose_breaker":
            e.answer([keys.index("breaks:99")] if "breaks:99" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if st["checked"]:
            return st
    raise AssertionError("照合に到達しなかった")


def test_keep_one_each_side_taps_rest(rules):
    """両陣営2体ずつ: 選んだ1体ずつが残り、他の3体がタップされる。"""
    st = _run(rules, ["T004", "T015"])
    assert st["cast"] and st["kept_you"] and st["kept_opp"] and st["checked"]


def test_empty_opponent_side_still_taps_rest(rules):
    """相手の場が空: 相手の choose は決定を出さず、自分の非選択だけタップされる。"""
    st = _run(rules, [])
    assert st["cast"] and st["kept_you"] and not st["kept_opp"] and st["checked"]
