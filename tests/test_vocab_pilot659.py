# -*- coding: utf-8 -*-
"""第659弾: dm08-017《レジェンド・アタッカー》（change_races_until_end_of_turn）。

呪文（火・コスト4）:
このターンが終わるまで、バトルゾーンにある自分のドラゴノイドはすべてドラゴンに
なり、パワーが+4000され、「W(ダブル)・ブレイカー」を得る。

要点（第659弾の新語彙）:
- 種族の「置換」を表す mod ``races`` を新設（add_races の追加とは別）。
  ``mod: {races: [ドラゴン], power: 4000, grant: [double_breaker]}`` を
  modify（duration: end_of_turn）で自分のバトルゾーンのドラゴノイド全員へ与える。
  races の置換は add_races の追加より先に適用する（_chars_calc）。
- defs.py の MOD_KEYS＋検証、schema.py の mod プロパティ、card.schema.json の
  再生成、core.py の _chars_calc 適用が1セット。Rust の chars_json は
  add_races も適用しないため、呪文の modify には Rust 変更は不要。
  ability_features の mod_key 語彙は MOD_KEYS から動的に作られるため追随不要。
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

FORM_1588 = {
    "id": "T1588", "name": "レジェンド・アタッカー型",
    "types": ["spell"], "civs": ["fire"],
    "cost": 4, "mana": 1,
    "text": ("このターンが終わるまで、バトルゾーンにある自分のドラゴノイドはすべてドラゴンに"
             "なり、パワーが+4000され、「W(ダブル)・ブレイカー」を得る。"),
    "spell": [
        {"op": "modify",
         "select": {"zone": "bz", "owner": "you",
                    "filter": {"races": ["ドラゴノイド"], "types": ["creature"]},
                    "count": "all"},
         "mod": {"races": ["ドラゴン"], "power": 4000, "grant": ["double_breaker"]},
         "duration": "end_of_turn"},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot659_parse_and_skeleton():
    d = find(PROTO, "T1588")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1588
    parse_card(d, TABLES)


def test_pilot659_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1588)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot659_invalid_forms():
    bad = copy.deepcopy(FORM_1588)
    bad["spell"][0]["mod"]["races"] = "ドラゴン"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1588)
    bad["spell"][0]["mod"]["races"] = []
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _bz_cid(e, p, defn):
    for c in e.zlist("bz", p):
        if e.s.cards[c].defn == defn:
            return c
    raise AssertionError(f"{defn} がバトルゾーンに無い: {[e.s.cards[c].defn for c in e.zlist('bz', p)]}")


def _run(rules, attack):
    """T1588 をターン1に唱える。attack なら T764 でプレイヤーへ攻撃して
    2枚ブレイクを確認し、そうでなければ相手ターンのはじめに効果の消滅を確認する。
    """
    e = setup(rules,
              {"bz": ["T764", "T001"], "hand": ["T1588"],
               "mana": ["T962"] * 4, "shield": ["T001"] * 5},
              {"shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    st = {"cast": False, "checked": False, "attacked": False,
          "breaker_opts": [], "shields_chosen": 0}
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
            if not st["cast"] and "play:T1588" in keys:
                e.answer([keys.index("play:T1588")])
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
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 1 and not st["checked"]:
                # 唱えた直後の自分の攻撃決定で特性を照合する
                assert st["cast"], "呪文が唱えられていない"
                ch = e.chars(_bz_cid(e, 0, "T764"))
                assert ch["races"] == ["ドラゴン"], ch["races"]
                assert ch["power"] == 6000, ch["power"]
                assert ch["breaks"] == 2, ch["breaks"]
                ch1 = e.chars(_bz_cid(e, 0, "T001"))
                assert ch1["races"] == ["テスト"], ch1["races"]
                assert ch1["power"] == 2000, ch1["power"]
                assert ch1["breaks"] == 1, ch1["breaks"]
                st["checked"] = True
            if attack and not st["attacked"] and "attack:T764:player" in keys:
                e.answer([keys.index("attack:T764:player")])
                st["attacked"] = True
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
        elif kind == "choose_breaker":
            st["breaker_opts"] = keys
            e.answer([keys.index("breaks:99")] if "breaks:99" in keys else [0])
        elif kind == "choose_shields":
            ans = list(range(d["min"]))
            st["shields_chosen"] += len(ans)
            e.answer(ans)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
        if attack and st["attacked"] and len(e.zlist("shield", 1)) == 3:
            return st
        if not attack and e.s.turn == 2 and kind == "charge" and d["player"] == 1:
            # 相手ターンのはじめ: 効果は消えている
            ch = e.chars(_bz_cid(e, 0, "T764"))
            assert ch["races"] == ["ドラゴノイド", "ビーストフォーク"], ch["races"]
            assert ch["power"] == 2000, ch["power"]
            assert ch["breaks"] == 1, ch["breaks"]
            return st
    raise AssertionError("照合に到達しなかった")


def test_races_power_and_double_break(rules):
    """ドラゴノイド T764 はドラゴンになり +4000・W・ブレイカーを得て2枚ブレイクする。"""
    st = _run(rules, attack=True)
    assert st["cast"] and st["checked"] and st["attacked"]
    # choose_breaker が出ない＝有効な breaks 値が1つだけ
    assert st["breaker_opts"] == []
    assert st["shields_chosen"] == 2


def test_effect_expires_at_end_of_turn(rules):
    """ターン終了時に種族・パワー・ブレイク数が元に戻る。"""
    st = _run(rules, attack=False)
    assert st["cast"] and st["checked"]
