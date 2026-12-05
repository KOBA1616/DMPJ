# -*- coding: utf-8 -*-
"""第661弾: dm05-007《神魂の守護者シュノーク・ラー》（replace_only_when_caused_by_opponent）。

光・コスト3・パワー3000・ガーディアン。ブロッカー／相手プレイヤーを攻撃できない。
「このクリーチャーがバトルゾーンにある間、相手によって自分のマナゾーンのカードが
自分の墓地に置かれるとき、そのカードを自分のマナゾーンに戻してもよい。」

要点（第661弾。新語彙なし・既存部品の組み合わせ）:
- 「相手によって」は ``when: {by: opp}``（移動イベントの解決者を照合する。
  ev_task が move イベントに by=解決者を刻む。自分の効果・コストによる移動には
  by が無く、照合しない）。
- 任意の置換は ``kind: replace`` ＋ ``optional: true``（諮問に decline が出る。
  シノビ型の先例）。「戻す」は置換で移動自体を無くす ``instead: []`` で表す
  （カードはマナゾーンにとどまる）。
- 対象は ``when.subject: {owner: you}``（自分のマナゾーンのカード）で絞る。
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

FORM_1590 = {
    "id": "T1590", "name": "シュノーク・ラー型",
    "types": ["creature"], "civs": ["light"],
    "cost": 3, "power": 3000, "races": ["ガーディアン"], "mana": 1,
    "keywords": ["blocker", "cannot_attack_player"],
    "text": ("ブロッカー(相手クリーチャーが攻撃するとき、このクリーチャーをタップして、"
             "その攻撃を阻止してよい。そのあと、その相手クリーチャーとバトルする)\n"
             "このクリーチャーは、相手プレイヤーを攻撃できない。\n"
             "このクリーチャーがバトルゾーンにある間、相手によって自分のマナゾーンのカードが"
             "自分の墓地に置かれるとき、そのカードを自分のマナゾーンに戻してもよい。"),
    "abilities": [
        {"kind": "replace", "optional": True,
         "when": {"event": "move", "from": "mana", "to": "graveyard",
                  "subject": {"owner": "you"}, "by": "opp"},
         "instead": []},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot661_parse_and_skeleton():
    d = find(PROTO, "T1590")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1590
    parse_card(d, TABLES)


def test_pilot661_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1590)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot661_invalid_forms():
    bad = copy.deepcopy(FORM_1590)
    bad["abilities"][0]["when"]["by"] = "nobody"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, mode):
    """mode: "accept"（相手のマナ焼きに置換を適用してとどめる）/
    "decline"（置換を断って墓地へ）/ "own"（自分の効果では置換が出ない）。
    """
    e = setup(rules,
              {"bz": ["T1590"], "hand": ["T1591"] if mode == "own" else [],
               "mana": ["T012", "T003", "T1215"], "shield": ["T001"] * 5},
              {"bz": ["T001"], "hand": ["T1215"],
               "mana": ["T1215"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    st = {"cast_own": False, "cast_opp": False, "replaced": None,
          "saw_replacement": False, "checked": False}
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            if mode == "own" and d["player"] == 1 and st["cast_own"] and not st["checked"]:
                # 自分の効果では置換の諮問は出ず、T012 は墓地へ（ターン1に攻撃決定は
                # 出ない: T1590 は cannot_attack_player で相手はアンタップのため）
                assert not st["saw_replacement"], "自分の効果で置換の諮問が出た"
                assert "T012" not in _defns(e, "mana", 0), _defns(e, "mana", 0)
                assert "T012" in _defns(e, "graveyard", 0), _defns(e, "graveyard", 0)
                st["checked"] = True
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 0:
            if mode == "own" and not st["cast_own"] and "play:T1591" in keys:
                e.answer([keys.index("play:T1591")])
                st["cast_own"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 1:
            if mode != "own" and not st["cast_opp"] and "play:T1215" in keys:
                e.answer([keys.index("play:T1215")])
                st["cast_opp"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            hit = [i for i, k in enumerate(keys) if "T012" in k]
            assert hit, f"T012 が選択肢に無い: {keys}"
            e.answer([hit[0]])
        elif kind == "choose_replacement":
            st["saw_replacement"] = True
            assert d["player"] == 0, "置換の諮問が相手に回っている"
            rep = [i for i, k in enumerate(keys) if k.startswith("replace:")]
            assert rep, f"置換の選択肢が無い: {keys}"
            if mode == "accept":
                e.answer([rep[0]])
                st["replaced"] = True
            else:
                assert "decline" in keys, f"decline が無い: {keys}"
                e.answer([keys.index("decline")])
                st["replaced"] = False
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "attack" and d["player"] == 0:
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack" and d["player"] == 1:
            if mode != "own" and st["cast_opp"] and not st["checked"]:
                assert st["saw_replacement"], "相手の効果で置換の諮問が出なかった"
                if mode == "accept":
                    assert "T012" in _defns(e, "mana", 0), _defns(e, "mana", 0)
                    assert "T012" not in _defns(e, "graveyard", 0), _defns(e, "graveyard", 0)
                else:
                    assert "T012" not in _defns(e, "mana", 0), _defns(e, "mana", 0)
                    assert "T012" in _defns(e, "graveyard", 0), _defns(e, "graveyard", 0)
                st["checked"] = True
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


def test_opponent_mana_burn_is_replaced(rules):
    """相手の効果で自分のマナが墓地へ置かれる時、置換でマナゾーンにとどまる。"""
    st = _run(rules, mode="accept")
    assert st["cast_opp"] and st["replaced"] is True


def test_declining_lets_it_go_to_graveyard(rules):
    """置換を断れば、相手の効果どおり墓地へ置かれる。"""
    st = _run(rules, mode="decline")
    assert st["cast_opp"] and st["replaced"] is False


def test_own_effect_does_not_trigger_replacement(rules):
    """自分の効果で自分のマナが墓地へ置かれる時は置換の諮問自体が出ない。"""
    st = _run(rules, mode="own")
    assert st["cast_own"] and not st["saw_replacement"]
