"""第759弾: W・マジボンバー（上2枚を見て2体まで出し、残りを好きな
順序で山札の上に戻す）。

- T1744 ダイナボルト型: 攻撃時の誘発を3段で書く。
  (1) choose {from_top: 2, look: true, count: all} as: pile で見る。
  (2) may の move で、手札または見た2枚からコスト6以下の
      クリーチャーを2体まで出す（select の zone を [hand, deck]、
      from_top: 2、count: 2 ＋ up_to: true で「まで」を表す）。
  (3) move {ref: pile, count: all, to: deck, order: choose} で残りを
      好きな順序で上に戻す。出したカードは世代が変わって参照から
      外れるため、残りだけが対象になる（第781弾の「残り」の形）。
- 実挙動: (1) 見た2枚を両方出す。(2) 手札から1体だけ出し、
  残りの2枚を入れ替えて戻すと山札の上が入れ替わる。
  (3) 出さなくても、見た2枚を戻す順序の確認は起きる。
"""
import copy
import os

import pytest

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402

TABLES = load_tables()

_TRIGGER = {
    "kind": "trigger",
    "when": {"event": "attack", "subject": "self"},
    "effect": [
        {"op": "choose",
         "select": {"zone": "deck", "owner": "you", "from_top": 2,
                    "look": True, "count": "all"},
         "as": "pile"},
        {"op": "may",
         "body": [
             {"op": "move",
              "select": {"zone": ["hand", "deck"], "from_top": 2,
                         "owner": "you",
                         "filter": {"types": ["creature"],
                                    "not_types": ["evolution"],
                                    "cost_le": 6},
                         "count": 2, "up_to": True},
              "to": "bz", "reason": "put"}]},
        {"op": "move",
         "select": {"ref": "pile", "count": "all"},
         "to": "deck", "reason": "put", "order": "choose"}]}

FORM_DMEX19_M4 = {
    "id": "dmex19-m4",
    "name": "爆龍皇 ダイナボルト",
    "types": ["creature"],
    "civs": ["light", "fire"],
    "cost": 7,
    "power": 9500,
    "races": ["ダイナマイト・ドラゴン", "チームボンバー"],
    "mana": 1,
    "keywords": ["speed_attacker", "double_breaker"],
    "abilities": [_TRIGGER],
    "source": {"official": "dmex19-m4", "review": "pending"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot759_parse(rules):
    parse_card(copy.deepcopy(FORM_DMEX19_M4), TABLES)
    parse_card(find(PROTO, "T1744"), TABLES)


def test_pilot759_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    import json
    import pathlib
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_DMEX19_M4)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot759_invalid_forms():
    bad = copy.deepcopy(FORM_DMEX19_M4)
    bad["abilities"][0]["effect"][2]["to"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _setup(rules, deck, hand):
    return scenario.build(rules, {
        "p0": {"deck": deck, "hand": hand,
               "mana": ["T004", "T1345", "T001", "T001", "T001",
                        "T001", "T001"],
               "shield": ["T002"]},
        "p1": {"deck": ["T002"] * 20, "shield": ["T002", "T002"]},
        "seed": 5})


def _bz_tops(e, p):
    return [e.s.cards[c].defn for c in e.s.zones["bz"][0]
            if e.s.cards[c].owner == p and e.s.cards[c].top_of < 0]


def _deck_head(e, p, n=2):
    # 山札の並びは先頭が上
    return [e.s.cards[c].defn for c in e.s.zones["deck"][p][:n]]


def _drive(e, may_answer, put_defns, order_answer):
    """T1744 を召喚して攻撃し、W・マジボンバーを処理する。"""
    s = e.s
    for _ in range(200):
        d = e.advance()
        if d is None or s.result is not None:
            break
        keys = [o.get("key") for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0:
            if "play:T1744" in keys:
                e.answer([keys.index("play:T1744")])
                continue
        if d["kind"] == "attack" and d["player"] == 0:
            if "attack:T1744:player" in keys:
                e.answer([keys.index("attack:T1744:player")])
                continue
        if d["kind"] == "pay_mana":
            e.answer([0])
        elif d["kind"] == "yes_no":
            e.answer([keys.index(may_answer)
                      if may_answer in keys else 0])
        elif d["kind"] == "choose_cards":
            idxs = []
            for j, o in enumerate(d["options"]):
                if ("cid" in o
                        and s.cards[o["cid"]].defn in put_defns
                        and s.cards[o["cid"]].zone
                        in ("deck", "hand")
                        and len(idxs) < d["max"]):
                    idxs.append(j)
            e.answer(idxs)
        elif d["kind"] == "order_cards":
            e.answer(order_answer)
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if s.turn >= 2:
            break


def test_pilot759_put_both_from_pile(rules):
    # 山札指定は末尾が上: 上2枚は T001, T004
    e = _setup(rules, ["T002", "T002", "T004", "T001"],
               ["T1744", "T002"])
    _drive(e, "yes", ("T001", "T004"), [0, 1])
    tops = _bz_tops(e, 0)
    assert "T001" in tops and "T004" in tops   # 見た2枚を両方出した
    assert _deck_head(e, 0)[0] == "T002"       # 残りは次のカード


def test_pilot759_put_one_from_hand_and_swap(rules):
    # 上2枚は T001, T002。手札の T004 だけを出す
    e = _setup(rules, ["T002", "T002", "T002", "T001"],
               ["T1744", "T004"])
    _drive(e, "yes", ("T004",), [1, 0])
    tops = _bz_tops(e, 0)
    assert "T004" in tops                      # 手札から1体だけ出た
    assert "T001" not in tops and "T002" not in tops
    # 残りの2枚を入れ替えて戻したので上が入れ替わる
    assert _deck_head(e, 0) == ["T002", "T001"]


def test_pilot759_decline_put_keeps_order(rules):
    e = _setup(rules, ["T002", "T002", "T002", "T001"],
               ["T1744", "T004"])
    _drive(e, "no", ("T004",), [0, 1])
    tops = _bz_tops(e, 0)
    assert "T004" not in tops                  # 出さない
    assert _deck_head(e, 0) == ["T001", "T002"]  # 順序はそのまま
