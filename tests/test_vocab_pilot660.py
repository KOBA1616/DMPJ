# -*- coding: utf-8 -*-
"""第660弾: dmrp07-s04《卍堕呪 ゾグジグス》（under_count）。

呪文（水・コスト6）:
自分のクリーチャーを１体選ぶ。そのクリーチャーに含まれるカード１枚につき、
カードを１枚引いてもよい。その後、そのクリーチャーに含まれるカード１枚につき、
相手のクリーチャーを１体選び、持ち主の手札に戻す。
このターン、自分の手札の枚数以下のコストを持つ呪文を、相手は唱えられない。

要点（第660弾。新語彙なし・既存部品の組み合わせ）:
- 「含まれるカード１枚につき」は ``{count: {under_of: {ref: target}}}`` の
  数え上げ式（choose で as: target に束縛したクリーチャーの下のカード数）。
  draw と bounce の count に同じ式を使う。
- バウンスはマクロ ``op: bounce``（move to hand reason: return）。
- 詠唱禁止は modify（deny: [cast]、duration: end_of_turn）で相手の手札の
  呪文へ与える。対象は filter の ``cost_le: {count: {zone: hand, owner: you}}``
  で絞る（解決時の自分の手札枚数で数える。dmrp02-040 の型）。
  「このターン」は自分のターンの終わりまでなので、相手のターン2では切れて
  いる。観測は第182弾（T422）の型で、自分のターン1の攻撃決定時点で
  ``permits(呪文, "cast")`` を照合し、相手ターン2の main で切れを確認する。
  （S・トリガー経由の観測はできない: エンジンの S・トリガー宣言は
  permits "s_trigger" を見て効果を直接実行するため、deny cast はそこに
  届かない。deny cast が main の play 選択肢を塞ぐことは permits の
  既定経路で確かめ済み。）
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

FORM_1589 = {
    "id": "T1589", "name": "ゾグジグス型",
    "types": ["spell"], "civs": ["water"],
    "cost": 6, "mana": 1, "races": ["魔導具"],
    "text": ("自分のクリーチャーを１体選ぶ。そのクリーチャーに含まれるカード１枚につき、"
             "カードを１枚引いてもよい。その後、そのクリーチャーに含まれるカード１枚につき、"
             "相手のクリーチャーを１体選び、持ち主の手札に戻す。\n"
             "このターン、自分の手札の枚数以下のコストを持つ呪文を、相手は唱えられない。"),
    "spell": [
        {"op": "choose", "as": "target",
         "select": {"zone": "bz", "owner": "you",
                    "filter": {"types": ["creature"]}, "count": 1}},
        {"op": "may",
         "body": [{"op": "draw",
                   "count": {"count": {"under_of": {"ref": "target"}}}}]},
        {"op": "bounce",
         "select": {"zone": "bz", "owner": "opp",
                    "filter": {"types": ["creature"]},
                    "count": {"count": {"under_of": {"ref": "target"}}}}},
        {"op": "modify",
         "select": {"zone": "hand", "owner": "opp",
                    "filter": {"types": ["spell"],
                               "cost_le": {"count": {"zone": "hand", "owner": "you"}}},
                    "count": "all"},
         "mod": {"deny": ["cast"]},
         "duration": "end_of_turn"},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot660_parse_and_skeleton():
    d = find(PROTO, "T1589")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1589
    parse_card(d, TABLES)


def test_pilot660_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json").read_text())
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1589)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot660_invalid_forms():
    bad = copy.deepcopy(FORM_1589)
    bad["spell"][3]["mod"]["deny"] = ["frobnicate"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _bz_tops_defns(e, p):
    return [e.s.cards[c].defn for c in e.bz_tops(p)]


def _run(rules, target):
    """ターン1に T1587 を T532 の上に進化で出し、T1589 を唱える。
    target が "T1587" なら下1枚分（ドロー1・バウンス1・詠唱禁止あり）、
    "T001" なら下0枚分（ドロー0・バウンス0・詠唱禁止なし）を検証する。
    詠唱禁止は「このターン」（自分のターン1）だけなので、自分の攻撃決定時点で
    permits を照合し（第182弾の型）、相手ターン2の main で切れを確認する。
    """
    e = setup(rules,
              {"bz": ["T532", "T001"], "hand": ["T1587", "T1589"],
               "mana": ["T1065"] * 2 + ["T012"] * 6, "shield": ["T001"] * 5},
              {"bz": ["T001", "T001"], "hand": ["T012", "T003"],
               "mana": ["T012"] * 6, "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    st = {"evolved": False, "cast": False, "targeted": False,
          "bounced": False, "hand_before": None}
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
            if not st["evolved"] and "play:T1587" in keys:
                e.answer([keys.index("play:T1587")])
                st["evolved"] = True
            elif not st["cast"] and "play:T1589" in keys:
                e.answer([keys.index("play:T1589")])
                st["cast"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "main" and d["player"] == 1:
            # 相手ターン2の main: 「このターン」の禁止は切れている
            assert st["cast"], "呪文が唱えられていない"
            assert "play:T012" in keys, f"T012 が唱えられない（切れていない？）: {keys}"
            assert "play:T003" in keys, f"T003 が唱えられない: {keys}"
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
            return st
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            if not st["targeted"]:
                # 対象クリーチャーの選択（自分の場: T1587／T001）
                hit = [i for i, k in enumerate(keys) if target in k]
                assert hit, f"対象 {target} が選択肢に無い: {keys}"
                e.answer([hit[0]])
                st["targeted"] = True
            elif not st["bounced"]:
                # バウンス対象の選択（相手の場: T001×2）
                assert target == "T1587", "下0枚のはずがバウンス選択が出た"
                e.answer([0])
                st["bounced"] = True
            else:
                e.answer(list(range(d["min"])))
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "attack" and d["player"] == 0:
            if e.s.turn == 1 and st["cast"]:
                # 唱えた直後の自分の攻撃決定でドロー・バウンス・詠唱禁止を照合する
                def _cid(defn):
                    return next(c for c in e.zlist("hand", 1)
                                if e.s.cards[c].defn == defn)
                if target == "T1587":
                    assert _defns(e, "hand", 0) == ["T001"], _defns(e, "hand", 0)
                    assert _defns(e, "hand", 1).count("T001") == 1, _defns(e, "hand", 1)
                    assert _bz_tops_defns(e, 1) == ["T001"], _bz_tops_defns(e, 1)
                    assert not e.permits(_cid("T012"), "cast"), "T012（コスト1）が唱えられてしまう"
                    assert e.permits(_cid("T003"), "cast"), "T003（コスト2）が唱えられない"
                else:
                    assert _defns(e, "hand", 0) == [], _defns(e, "hand", 0)
                    assert _defns(e, "hand", 1) == ["T012", "T003"], _defns(e, "hand", 1)
                    assert _bz_tops_defns(e, 1) == ["T001", "T001"], _bz_tops_defns(e, 1)
                    assert e.permits(_cid("T012"), "cast"), "T012 が唱えられない"
                    assert e.permits(_cid("T003"), "cast"), "T003 が唱えられない"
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
    raise AssertionError("相手ターン2の照合に到達しなかった")


def test_under_one_draws_and_bounces_and_denies(rules):
    """下1枚: 1ドロー・相手1体バウンス・自分のターン中はコスト1以下の呪文を唱えられない（コスト2は唱えられる）。相手ターンでは切れている。"""
    st = _run(rules, target="T1587")
    assert st["evolved"] and st["cast"] and st["targeted"] and st["bounced"]


def test_under_zero_draws_nothing_and_denies_nothing(rules):
    """下0枚: ドロー0・バウンス0・詠唱禁止なし（コスト1の呪文も自分のターン中に唱えられる）。"""
    st = _run(rules, target="T001")
    assert st["evolved"] and st["cast"] and st["targeted"] and not st["bounced"]
