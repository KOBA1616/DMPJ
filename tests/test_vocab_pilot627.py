"""語彙パイロット第627弾: attack_trigger_grant
（《完全攻撃革命》「このターン、自分のドラゴンが攻撃する時、
そのクリーチャーはパワー+10000を得、バトル中破壊されない」、
pure 1件）。

新規語彙: 呪文による「このターン」誘発付与。
- spell は delayed_trigger（duration 既定 end_of_turn、once: false
  で期間中の各攻撃に発火。dmrp04m-017 の登録先例）で表す。
- when は attack＋subject {owner: you, filter: {race_has: ドラゴン}}
  （race_has は部分一致のためレッド・コマンド・ドラゴン等にも当たる）。
- 効果は modify 2発: power: 10000（duration: end_of_turn）＋
  battle_indestructible: true（duration: during_attack。mod 自体は
  登録済み）。
- partial の text は「攻撃する時」だけの退化値だったため、rejects 行の
  公式全文で補完する。
踏み台: 攻撃役は T1551（レッド・コマンド・ドラゴン。race_has: ドラゴンに
当たる）。対照の非ドラゴン攻撃役は T005。防御側はタップした T001。
呪文は手札から唱える（マナは火の T005×4。支払いが一意のため
pay_mana 決定は出ないことがある）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1552 = ("このターン、自分のドラゴンが攻撃する時、そのクリーチャーは"
             "パワー+10000を得、バトル中破壊されない。")

FORM_1552 = {
    "id": "T1552", "name": "T1552 完全攻撃革命型",
    "types": ["spell"], "civs": ["fire"],
    "cost": 4, "mana": 1, "text": TEXT_1552,
    "spell": [
        {"op": "delayed_trigger",
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"race_has": "ドラゴン"}}},
         "effect": [
             {"op": "modify",
              "select": {"ref": "event.subject"},
              "mod": {"power": 10000},
              "duration": "end_of_turn"},
             {"op": "modify",
              "select": {"ref": "event.subject"},
              "mod": {"battle_indestructible": True},
              "duration": "during_attack"}],
         "once": False},
    ],
}

SPELL = "T1552"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot627_parse_and_skeleton():
    d = find(PROTO, "T1552")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1552
    parse_card(d, TABLES)


def test_pilot627_form_matches_json_schema():
    import copy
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_1552)))
    assert not errs, [str(e)[:200] for e in errs]


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive(e, attacker, stop=None, limit=400):
    """呪文を唱えてから attacker でタップした T001 を攻撃する。
    チャージは常に pass。"""
    state = {"attacked": 0, "cast": 0}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and f"play:{SPELL}" in keys:
            e.answer([keys.index(f"play:{SPELL}")])
            state["cast"] += 1
        elif kind == "pay_mana":
            # 支払いは火マナ4枚で一意（出ないこともある）
            e.answer(list(range(len(keys))))
        elif kind == "attack" and state["attacked"] == 0:
            want = f"attack:{attacker}:T001"
            if want in keys:
                e.answer([keys.index(want)])
                state["attacked"] += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind in ("charge", "main"):
            e.answer([keys.index("pass")] if "pass" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def test_pilot627_dragon_attack_grants(rules):
    """ドラゴンが攻撃すると誘発し、パワー+10000（17000）になって
    バトルに勝つ。"""
    e = setup(rules, {"bz": ["T1551"], "hand": [SPELL],
                      "mana": ["T005"] * 4, "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = _drive(e, "T1551",
                stop=lambda e: _in_zone(e, "graveyard", 1, "T001"))
    assert st["cast"] == 1
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 1, "T001")
    assert e.chars(_bz_cid(e, 0, "T1551"))["power"] == 17000


def test_pilot627_nondragon_attack_no_grant(rules):
    """対照: ドラゴン以外（T005）が攻撃しても誘発せず、パワーは
    3000のままバトルに勝つ。"""
    e = setup(rules, {"bz": ["T005"], "hand": [SPELL],
                      "mana": ["T005"] * 4, "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = _drive(e, "T005",
                stop=lambda e: _in_zone(e, "graveyard", 1, "T001"))
    assert st["cast"] == 1
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 1, "T001")
    assert e.chars(_bz_cid(e, 0, "T005"))["power"] == 3000
