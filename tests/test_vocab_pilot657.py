"""第657弾 battle_result_replacement（「クリーチャーが、このクリーチャーとの
バトルに負けて破壊される時、そのクリーチャーを墓地に置くかわりに持ち主の
手札に戻してもよい」）の語彙パイロット。

対象: promoy5-036《無敵巨兵パラディーンＳ》（水・コスト1・パワー4000・
グレートメカオー・進化）。同名の別刷りなし。

- 形は第639弾 battle_lose_replacement の確立形の転用: kind: replace＋
  when {event: move, from: bz, to: graveyard, reason: destroy,
  battle: true}＋instead [move event.subject → hand]。第639弾では
  subject: self（敗者自身の能力）だったが、本弾は勝者側の能力のため
  subject は敗者（相手クリーチャー）で、when には opponent: self
  （バトル相手＝能力の持ち主）を付ける。敗者移動レコードの opponent
  は第639弾のエンジン変更で載るようになっている。
- 「してもよい」があるため optional: true。置換の諮問は
  choose_replacement で、適用する場合は replace:T1585:0、辞退する
  場合は decline を選ぶ（events.py _replacement）。
- 踏み台: T1172（光・グレートメカオー・パワー2000＝進化元）、
  T1482（水マナ役）、相手のバトル相手役は T001（パワー2000）。
  シナリオは自分のターン1の charge 決定から始まる。
  - 自ターン1: 手札の T1585 を T1172 の上に進化で出す。
  - 相手ターン1: T001 がプレイヤーを攻撃（タップさせる）。
  - 自ターン2: T1585 が T001 を攻撃して勝つ。T001 は破壊される
    移動になり、置換の諮問が出る。適用すれば T001 は相手の手札へ、
    辞退すれば墓地へ行く。相手ターン2の最初の決定時点で照合する。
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

FORM_1585 = {
    "id": "T1585", "name": "パラディーン型",
    "types": ["creature", "evolution"], "civs": ["water"],
    "cost": 1, "power": 4000,
    "races": ["グレートメカオー"], "mana": 1,
    "text": ("進化―自分のグレートメカオー１体の上に置く。クリーチャーが、"
             "このクリーチャーとのバトルに負けて破壊される時、そのクリーチャーを"
             "墓地に置くかわりに持ち主の手札に戻してもよい。"),
    "evolve_from": {"races": ["グレートメカオー"]},
    "abilities": [
        {"kind": "replace",
         "when": {"event": "move", "from": "bz", "to": "graveyard",
                  "reason": "destroy", "battle": True, "opponent": "self"},
         "optional": True,
         "instead": [
             {"op": "move", "select": {"ref": "event.subject"},
              "to": "hand", "reason": "put"},
         ]},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot657_parse_and_skeleton():
    d = find(PROTO, "T1585")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1585
    parse_card(d, TABLES)


def test_pilot657_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1585)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot657_invalid_forms():
    bad = copy.deepcopy(FORM_1585)
    bad["abilities"][0]["when"]["event"] = "frobnicate"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1585)
    bad["abilities"][0]["when"]["opponent"] = "nobody"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, apply_replace):
    """T1585 を進化で出し、相手 T001 とバトルして置換を適用／辞退する。
    相手ターン2の最初の決定時点で墓地・手札・バトルゾーンを照合する。"""
    e = setup(rules,
              {"bz": ["T1172"], "hand": ["T1585"], "mana": ["T1482"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    played = False
    attacked = False
    replaced = False
    for _ in range(500):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if e.s.turn == 4 and replaced:
            assert "T1585" in _defns(e, "bz", 0), _defns(e, "bz", 0)
            assert "T001" not in _defns(e, "bz", 1), _defns(e, "bz", 1)
            if apply_replace:
                assert "T001" not in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
                assert _defns(e, "hand", 1).count("T001") >= 1, _defns(e, "hand", 1)
            else:
                assert "T001" in _defns(e, "graveyard", 1), _defns(e, "graveyard", 1)
            return
        if kind == "choose_replacement":
            assert attacked, "置換の諮問が攻撃前に出た"
            if apply_replace:
                hit = [i for i, k in enumerate(keys) if k.startswith("replace:")]
                assert hit, keys
                e.answer(hit[:1])
            else:
                assert "decline" in keys, keys
                e.answer([keys.index("decline")])
            replaced = True
        elif kind == "main" and d["player"] == 0:
            if e.s.turn == 1 and not played and "play:T1585" in keys:
                e.answer([keys.index("play:T1585")])
                played = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            # 進化元の選択: T1172 を選ぶ
            hit = [i for i, k in enumerate(keys) if "T1172" in k]
            e.answer(hit[:1] if hit else list(range(d["min"])))
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 3 and "attack:T1585:T001" in keys:
                e.answer([keys.index("attack:T1585:T001")])
                attacked = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack" and d["player"] == 1:
            if e.s.turn == 2 and "attack:T001:player" in keys:
                e.answer([keys.index("attack:T001:player")])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif kind == "choose_shields":
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("置換の解決を確認できなかった")


def test_pilot657_battle_result_replacement_apply(rules):
    """置換を適用すると、バトルに負けた T001 は墓地へ行かず相手の手札へ戻る。"""
    _run(rules, apply_replace=True)


def test_pilot657_battle_result_replacement_decline(rules):
    """置換を辞退すると、バトルに負けた T001 は通常どおり墓地へ行く。"""
    _run(rules, apply_replace=False)
