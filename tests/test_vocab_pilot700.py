# -*- coding: utf-8 -*-
"""第700弾: reveal_until_matching_cost — コストが同じカードが２枚出るまで
山札の上から表向きにする。

対象: dm23ex2-cho011 神の試練（水 / コスト5、呪文）。text は公式行に一致
（by_product 23ex2.jsonl）。同名別刷り dm22rp1-tr8 / dmex15-b014
（同名・同文明・同コスト・同文。22rp1/ex15 版は「カードが１枚もなくても」
の表記だが同一カード）。

エンジン変更（本弾）: reveal_until に same_cost: N を追加。same_name
（第686弾）と同じ構造で、数えるキーが名前ではなくコスト。N枚に達した
コストのカード群を as に、それ以外を rest_as に束縛する。N枚に達しな
かった場合は as は空で、公開したカードはすべて rest_as に入る。
defs（opvocab）＋ops（op_reveal_until の same_name 分岐をキー関数で
一般化）＋schema 再生成のセット。Rust 側に reveal_until の実装は無く、
スタンプは再記録しない（第654弾と同一の扱い）。

形: 呪文は spell: リスト。「山札をすべて表向きにした場合」は公開枚数
（pair＋shown_rest の count の和）が reveal 前の山札枚数と等しいこと
で判定する（公開したカードは山札に残るため、判定時点の山札枚数＝
reveal 前の山札枚数）。該当すれば extra_turn＋no_lose {player: you,
duration: permanent, deck_out_only: true}（「残りのゲーム中、山札が
なくても負けない」。DURATIONS_FIXED に permanent あり）。その後、
公開したカード（pair＋shown_rest）をすべて手札に加える（move
{to: hand, reason: put}）。

テスト上の注意:
- 山札の指定順序は逆順でトップになる。deck: [C, B, A] は上から [A, B, C]。
- コスト: T003=2（水呪文）、T004=3（光）、T005=3（火）、T010=4（水）、T009=1（水）。
- 追加ターンの判定は「唱えた後に最初に現れる charge のプレイヤー」で取る。
  charge 決定時点ではターン開始ドローはまだ起きていない（第701弾）ため、
  no_lose の確認は charge に pass で答えて先へ進め、自分の main 決定に
  到達することでも見る。
- 先手のターン1にはドローが無い（500.6）。初期手札は指定分のみ。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

FORM_T1682 = {
    "id": "T1682", "name": "神の試練型",
    "types": ["spell"], "civs": ["water"],
    "cost": 5, "mana": 1,
    "text": ("コストが同じカードが２枚出るまで、自分の山札の上からカードを表向きにする。\n"
             "こうして自分の山札をすべて表向きにした場合、このターンの後に自分のターンを追加し、"
             "残りのゲーム中、自分の山札のカードがなくとも、自分はゲームに負けない。\n"
             "表向きにしたカードをすべて手札に加える。"),
    "spell": [
        {"op": "reveal_until", "same_cost": 2,
         "as": "pair", "rest_as": "shown_rest"},
        {"op": "if",
         "cond": {"cmp": [{"sum": [{"count": {"ref": "pair"}},
                                  {"count": {"ref": "shown_rest"}}]},
                         "==",
                         {"count": {"zone": "deck", "owner": "you"}}]},
         "then": [
             {"op": "extra_turn"},
             {"op": "no_lose", "player": "you",
              "duration": "permanent", "deck_out_only": True},
         ]},
        {"op": "move",
         "select": {"ref": "pair", "count": "all"},
         "to": "hand", "reason": "put"},
        {"op": "move",
         "select": {"ref": "shown_rest", "count": "all"},
         "to": "hand", "reason": "put"},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def _hand_defns(e, player):
    return [e.s.cards[c].defn for c in e.zlist("hand", player)]


def _deck_defns(e, player):
    return [e.s.cards[c].defn for c in e.zlist("deck", player)]


def _has_no_lose(e, player):
    return any(
        (ce.get("no_lose") or {}).get("player") == player
        and ce["no_lose"].get("deck_out_only")
        and ce.get("duration") == "permanent"
        for ce in e.s.continuous)


def _generic_answer(e, d):
    kind = d["kind"]
    keys = [o["key"] for o in d["options"]]
    if kind == "block":
        e.answer([keys.index("no_block")] if "no_block" in keys
                 else list(range(d.get("min", 0))))
    elif kind == "pay_mana":
        e.answer(list(range(d["min"])))
    elif kind == "yes_no":
        e.answer([0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d.get("min", 0))))


def _drive_until_charge_after_cast(e, limit=800):
    """T1682 を唱え、唱えた後に最初に現れる charge 決定を返す（未回答）。
    戻り値は (charge 決定, charge のプレイヤー)。"""
    cast = False
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge" and cast:
            return d, d["player"]
        if kind == "main" and d["player"] == 0 and not cast \
                and "play:T1682" in keys:
            e.answer([keys.index("play:T1682")])
            cast = True
            continue
        _generic_answer(e, d)
    raise AssertionError("limit reached")


def _drive_past_charge_to_main(e, charge, limit=800):
    """charge 決定に pass で答え、自分の main 決定が出るまで進める。
    空山札からのターン開始ドローを生き延びることが no_lose の証明になる。"""
    keys = [o["key"] for o in charge["options"]]
    e.answer([keys.index("pass")] if "pass" in keys
             else list(range(charge.get("min", 0))))
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        if d["kind"] == "main" and d["player"] == 0:
            return d
        _generic_answer(e, d)
    raise AssertionError("limit reached")


def _setup(rules, deck, deck_left):
    return setup(rules,
                 {"hand": ["T1682"],
                  "mana": ["T003"] * 5,
                  "deck": deck},
                 {},
                 filler="T001", deck_size=20, deck_left=deck_left)


def test_pilot700_parse():
    d = find(PROTO, "T1682")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_T1682
    parse_card(d, TABLES)


def test_pilot700_form_matches_json_schema():
    import json
    import pathlib
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_T1682)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot700_invalid_forms():
    bad = copy.deepcopy(FORM_T1682)
    del bad["spell"][0]["as"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_T1682)
    bad2["spell"][0]["same_cost"] = [1, 2]
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def test_pilot700_pair_found_no_extra_turn(rules):
    """山札の上から [T003(2), T004(3), T005(3), ...] を公開し、コスト3が
    2枚出た時点で止まる。公開した3枚は手札に加わり、山札には T010・T009
    が残る。山札をすべて公開していないため追加ターンは無く、次に現れる
    charge は相手のもの。"""
    e = _setup(rules, ["T009", "T010", "T005", "T004", "T003"], [5, None])
    _, player = _drive_until_charge_after_cast(e)
    assert player == 1
    assert sorted(_hand_defns(e, 0)) == ["T003", "T004", "T005"]
    assert sorted(_deck_defns(e, 0)) == ["T009", "T010"]
    assert not _has_no_lose(e, 0)


def test_pilot700_all_revealed_extra_turn_and_no_lose(rules):
    """山札3枚 [T003(2), T004(3), T010(4)] はコストがすべて異なるため
    ペアが出ず、山札をすべて公開する。公開した3枚は手札に加わり山札は
    空になるが、追加ターンが付き、no_lose（permanent・deck_out_only）
    が載る。charge に pass で答えて先へ進むと、空山札からのターン開始
    ドローでも負けず、自分の main 決定に到達する。"""
    e = _setup(rules, ["T010", "T004", "T003"], [3, None])
    charge, player = _drive_until_charge_after_cast(e)
    assert player == 0
    assert sorted(_hand_defns(e, 0)) == ["T003", "T004", "T010"]
    assert _deck_defns(e, 0) == []
    assert _has_no_lose(e, 0)
    _drive_past_charge_to_main(e, charge)
    assert sorted(_hand_defns(e, 0)) == ["T003", "T004", "T010"]
    assert _deck_defns(e, 0) == []
    assert _has_no_lose(e, 0)
