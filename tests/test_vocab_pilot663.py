# -*- coding: utf-8 -*-
"""第663弾: dm06-021《キュロロ》（choose_own_shields_to_be_broken）。

水・コスト6・パワー2000・サイバーロード。
「このクリーチャーがバトルゾーンにある間、自分のシールドが相手のクリーチャーに
ブレイクされるとき、ブレイクされるシールドを裏向きのまま自分で選ぶ。」

要点（第663弾。エンジン変更あり）:
- 新しい mod キー ``break_chooser: victim``（「シールドの持ち主が選ぶ」）。
  キュロロは affects: self の常在型でこの mod を持つ。
- ブレイクの選択者は h_break（dmsim/engine/combat.py）の phase 0 で決める。
  従来は攻撃者（t["by"]）固定だったが、被害者のバトルゾーンに
  break_chooser: victim の常在型があれば被害者が選ぶ
  （core.py の _shield_break_chooser。zone／if も見る）。
- エンジン変更は5点のセット: (1) dmsim/cards/defs.py（MOD_KEYS＋validation）、
  (2) dmsim/cards/schema.py（mod の enum。card.schema.json を再生成）、
  (3) dmsim/engine/core.py（_shield_break_chooser）、
  (4) dmsim/engine/combat.py（h_break phase 0 で選択者を使う）、
  (5) rust/dmcore/src/engine.rs（h_break phase 0 の選択者。cargo check 済み、
  maturin build --release --offline → wheel を --target /home/hatch/workspace/.pylibs
  へ pip install し dmcore available: True を確認）。combat.py／core.py を
  変えたので rust_stamp は tests/test_rust_*.py を通してから記録し直すこと。
- 「裏向きのまま」は選択肢の名前が "?" のままであることで観測する
  （攻撃者が選ぶ場合と同じく中身は見えない。変わるのは選択者だけ）。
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

FORM_1593 = {
    "id": "T1593", "name": "キュロロ型",
    "types": ["creature"], "civs": ["water"],
    "cost": 6, "power": 2000, "races": ["サイバーロード"], "mana": 1,
    "text": ("このクリーチャーがバトルゾーンにある間、自分のシールドが相手のクリーチャーに"
             "ブレイクされるとき、ブレイクされるシールドを裏向きのまま自分で選ぶ。"),
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"break_chooser": "victim"}},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot663_parse_and_skeleton():
    d = find(PROTO, "T1593")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1593
    parse_card(d, TABLES)


def test_pilot663_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1593)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot663_invalid_forms():
    bad = copy.deepcopy(FORM_1593)
    bad["abilities"][0]["mod"]["break_chooser"] = "attacker"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _run(rules, with_kyuroro):
    """相手の T001 がプレイヤーを攻撃してシールドを1枚ブレイクする。
    キュロロあり: choose_shields は被害者（自分）に回り、T960 のシールドを選べる。
    キュロロなし: choose_shields は攻撃者（相手）に回る。
    """
    e = setup(rules,
              {"bz": ["T1593"] if with_kyuroro else ["T001"],
               "mana": ["T012"] * 6,
               "shield": ["T960", "T001", "T001", "T001", "T001"]},
              {"bz": ["T001"], "mana": ["T001"] * 5, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    t960 = next(c for c in e.zlist("shield", 0) if e.s.cards[c].defn == "T960")
    st = {"attacked": False, "chooser": None, "chose_t960": False,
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
        elif kind == "main":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "attack" and d["player"] == 1:
            if not st["attacked"] and "attack:T001:player" in keys:
                e.answer([keys.index("attack:T001:player")])
                st["attacked"] = True
            elif st["attacked"] and not st["checked"]:
                # ブレイク後の攻撃決定で照合する
                if with_kyuroro:
                    assert st["chooser"] == 0, f"選択者が被害者でない: {st['chooser']}"
                    assert st["chose_t960"], "T960 のシールドを選べていない"
                    assert "T960" in _defns(e, "hand", 0), _defns(e, "hand", 0)
                    assert len(_defns(e, "shield", 0)) == 4, _defns(e, "shield", 0)
                else:
                    assert st["chooser"] == 1, f"選択者が攻撃者でない: {st['chooser']}"
                st["checked"] = True
            elif "pass" in keys:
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
            st["chooser"] = d["player"]
            # 裏向きのまま: 選択肢の名前は "?"（中身は見えない）
            assert all(o.get("name") == "?" for o in d["options"]), d["options"]
            if with_kyuroro:
                hit = [i for i, o in enumerate(d["options"]) if o.get("cid") == t960]
                assert hit, "T960 のシールドが選択肢に無い"
                e.answer([hit[0]])
                st["chose_t960"] = True
            else:
                e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        elif kind == "choose_breaker":
            e.answer([keys.index("breaks:99")] if "breaks:99" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if st["checked"]:
            return st
    raise AssertionError("照合に到達しなかった")


def test_victim_chooses_own_shield(rules):
    """キュロロあり: ブレイクされるシールドを被害者（自分）が選べる。"""
    st = _run(rules, with_kyuroro=True)
    assert st["attacked"] and st["chooser"] == 0 and st["chose_t960"]


def test_attacker_chooses_without_kyuroro(rules):
    """キュロロなし: ブレイクされるシールドは攻撃者が選ぶ（従来どおり）。"""
    st = _run(rules, with_kyuroro=False)
    assert st["attacked"] and st["chooser"] == 1 and not st["chose_t960"]
