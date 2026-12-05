"""第652弾: blocker_dies_after_battle_even_if_wins（dm01-028
ブラック・スレイヤー）。

- 呪文（闇・コスト1）: このターン、自分のクリーチャーをブロック
  した相手クリーチャーはすべて、バトルに勝っても持ち主の墓地に
  置かれる。
- 設計: 呪文の解決時に delayed_trigger を2つ作る（duration は
  end_of_turn を明示。once は既定 true のため false を明示）。
  (1) block 誘発（subject: {owner: opp}、attacker: {owner: you}）で
  その攻撃だけの印（mark {name: black_slayer_blocked, scope: attack}）
  を立てる。(2) battle_end 誘発（subject: {owner: opp}、once: false）
  で印が立っていれば event.subject を destroy する。敗者はバトル
  終了時点で既に墓地にあり ref の世代が進んでいるため、select の
  alive 判定で空になり何もしない（勝ったブロッカーだけが破壊される。
  第684弾と同型）。ブロックされずに直接攻撃されたクリーチャーが
  勝った場合は印が立っていないため破壊されない。
- 先行形: 呪文内の delayed_trigger（dm23rp1-036）、mark＋marked
  の scope: attack（dm24ex3-rp3001 逆転撃）、battle_end の両参加者
  ぶん（combat.py）、block イベントの attacker フィルタ
  （events.py の when 照合）。
- テスト上の注意: 支払いは闇マナ1枚のみのため pay_mana 決定自体が
  出ない（第645弾の教訓と同型）。ブロック決定は kind "block" で
  選択肢 key は bz:T004:0 形（部分一致で選ぶ）。相手クリーチャー
  の tapped は setup 直後に直接設定する（第648弾の確立形。相手
  ターン開始のアンタップはまだ来ないため自分のターン1中は維持
  される）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import copy  # noqa: E402
import json  # noqa: E402
import pathlib  # noqa: E402

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()


@pytest.fixture(scope="module")
def rules():
    return full_rules()


FORM_1577 = {
    "id": "T1577",
    "name": "ブラック・スレイヤー",
    "types": ["spell"],
    "civs": ["darkness"],
    "cost": 1,
    "mana": 1,
    "text": "このターン、自分のクリーチャーをブロックした相手クリーチャーはすべて、バトルに勝っても持ち主の墓地に置かれる。",
    "spell": [
        {
            "op": "delayed_trigger",
            "when": {
                "event": "block",
                "subject": {"owner": "opp"},
                "attacker": {"owner": "you"},
            },
            "duration": "end_of_turn",
            "once": False,
            "effect": [
                {
                    "op": "mark",
                    "name": "black_slayer_blocked",
                    "scope": "attack",
                },
            ],
        },
        {
            "op": "delayed_trigger",
            "when": {
                "event": "battle_end",
                "subject": {"owner": "opp"},
            },
            "duration": "end_of_turn",
            "once": False,
            "effect": [
                {
                    "op": "if",
                    "cond": {
                        "marked": {
                            "name": "black_slayer_blocked",
                            "scope": "attack",
                        },
                    },
                    "then": [
                        {
                            "op": "destroy",
                            "select": {"ref": "event.subject"},
                        },
                    ],
                },
            ],
        },
    ],
}


def test_pilot652_parse_and_skeleton():
    d = find(PROTO, "T1577")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1577
    parse_card(d, TABLES)


def test_pilot652_form_matches_json_schema():
    import jsonschema
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1577)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot652_invalid_forms():
    bad = copy.deepcopy(FORM_1577)
    bad["spell"][0]["duration"] = "forever"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_1577)
    bad2["spell"][1]["effect"][0]["cond"] = {"frobnicate": 1}
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.s.zones[zone][p])


def _in_bz(e, p, defn):
    """bz は共有ゾーンのため zones["bz"][p] ではなく bz_tops(p) で
    照合する（zones["bz"][1] は空で、両プレイヤーのクリーチャーが
    zones["bz"][0] に入っている）。"""
    return any(e.s.cards[c].defn == defn for c in e.bz_tops(p))


def _drive(rules, cast_spell, attack_target, block_with, tap_opp=False):
    """T1577 を唱えてから（cast_spell が False なら唱えない）T001 で
    攻撃する。block_with が "T004" なら相手は T004 でブロックし、
    "no_block" ならブロックしない。tap_opp なら相手 T004 を setup
    直後にタップして直接攻撃の対照にする。停止条件は T001 が墓地
    にあること（バトルが解決した証拠）か、シールドが減ったこと
    （ブロックされずに通った証拠）。"""
    e = setup(rules,
              {"hand": ["T1577"] if cast_spell else [],
               "mana": ["T1445"],
               "bz": ["T001"], "shield": ["T001"] * 5},
              {"bz": ["T004"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    if tap_opp:
        e.s.cards[_bz_cid(e, 1, "T004")].tapped = True
    state = {"cast": False, "attacked": 0, "blocked": False}
    for _ in range(400):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d.get("player") == 0:
            if "play:T1577" in keys and not state["cast"]:
                e.answer([keys.index("play:T1577")])
                state["cast"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "attack" and d.get("player") == 0:
            want = f"attack:T001:{attack_target}"
            if want in keys:
                e.answer([keys.index(want)])
                state["attacked"] += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "block" and d.get("player") == 1:
            if block_with == "T004":
                idx = next(i for i, k in enumerate(keys) if "T004" in k)
                e.answer([idx])
                state["blocked"] = True
            else:
                e.answer([keys.index("no_block")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if _in_zone(e, "graveyard", 0, "T001"):
            break
        if len(e.zlist("shield", 1)) < 5:
            break
    return e, state


def test_pilot652_block_win_destroyed(rules):
    """唱えてブロック: T004（3000）が T001（2000）に勝つが、
    バトルの後に墓地へ行く。T001 も墓地へ。シールドは5枚のまま。"""
    e, st = _drive(rules, True, "player", "T004")
    assert st["cast"]
    assert st["attacked"] == 1
    assert st["blocked"]
    assert _in_zone(e, "graveyard", 1, "T004")
    assert _in_zone(e, "graveyard", 0, "T001")
    assert len(e.zlist("shield", 1)) == 5


def test_pilot652_no_spell_blocker_survives(rules):
    """対照（唱えない）: T004 が勝って場に残る。T001 は墓地へ。"""
    e, st = _drive(rules, False, "player", "T004")
    assert not st["cast"]
    assert st["attacked"] == 1
    assert st["blocked"]
    assert _in_bz(e, 1, "T004")
    assert _in_zone(e, "graveyard", 0, "T001")


def test_pilot652_direct_attack_no_destroy(rules):
    """対照（唱えて直接攻撃）: タップした T004 を直接攻撃して T004 が
    勝っても、ブロックではないため場に残る。"""
    e, st = _drive(rules, True, "T004", "no_block", tap_opp=True)
    assert st["cast"]
    assert st["attacked"] == 1
    assert not st["blocked"]
    assert _in_bz(e, 1, "T004")
    assert _in_zone(e, "graveyard", 0, "T001")


def test_pilot652_no_block_no_destroy(rules):
    """対照（唱えてブロックなし）: ブロックされずに攻撃が通り、
    シールドが1枚減る。T004 は場に残る。"""
    e, st = _drive(rules, True, "player", "no_block")
    assert st["cast"]
    assert st["attacked"] == 1
    assert not st["blocked"]
    assert _in_bz(e, 1, "T004")
    assert len(e.zlist("shield", 1)) == 4
