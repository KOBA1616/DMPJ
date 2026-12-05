"""第654弾: being_attacked_power（dm39-036 涅槃の守護者パドゥマ）。

- 光・コスト3・パワー2500・ガーディアン。「攻撃されている間、この
  クリーチャーのパワーは+4000される。」
- エンジン変更（本パイロットと同セット）: mod power_when に when:
  attacked（攻撃対象のクリーチャーである間だけ）を追加。既存の
  attacking / blocking / not_attacking では「攻撃されている間」だけ
  を指せない（not_attacking は攻撃の無い間も付く。第316〜320弾
  評価の指摘どおり）。変更箇所は defs.py の検証、dmsim/cards/
  schema.py の enum、core._power_when の照合、rustcore.py の
  _ok_power_when、rust/dmcore/src/engine.rs の power_when_amount
  （ソースのパリティのみ。cargo が無く再構築できないため rust_stamp
  は据え置き＝第280弾の先例どおり、core.py の変更でスタンプは
  stale になり Rust は自動で使われない）、card.schema.json の再生成。
  新規 GameState フィールドなし（state.rs 変更なし）。
- 形は kind: static＋affects: self＋mod: {power_when: {amount: 4000,
  when: attacked}}（パワーアタッカー型の確立形）。
- テスト上の注意: 攻撃対象にするには T1579 がタップしている必要が
  ある。自分のクリーチャーの setup 直後の tapped は自分のターン1
  開始のアンタップで消えるため、tap_late（相手ターン開始時の最初の
  決定で付け直す。第648弾の教訓）を使う。攻撃決定の key は攻撃側の
  defn（attack:T1544:T1579）。クリーチャーへの直接攻撃にはブロック
  決定は出ない。bz は共有ゾーンのため bz_tops(p) で照合する。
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


FORM_1579 = {
    "id": "T1579",
    "name": "涅槃の守護者パドゥマ",
    "types": ["creature"],
    "civs": ["light"],
    "cost": 3,
    "power": 2500,
    "races": ["ガーディアン"],
    "mana": 1,
    "text": "攻撃されている間、このクリーチャーのパワーは+4000される。",
    "abilities": [
        {
            "kind": "static",
            "affects": "self",
            "mod": {
                "power_when": {"amount": 4000, "when": "attacked"},
            },
        },
    ],
}


def test_pilot654_parse_and_skeleton():
    d = find(PROTO, "T1579")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1579
    parse_card(d, TABLES)


def test_pilot654_form_matches_json_schema():
    import jsonschema
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1579)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot654_invalid_forms():
    bad = copy.deepcopy(FORM_1579)
    bad["abilities"][0]["mod"]["power_when"]["when"] = "defending"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_1579)
    del bad2["abilities"][0]["mod"]["power_when"]["amount"]
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_bz(e, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.bz_tops(p))


def _in_zone(e, zone, p, defn):
    return any(e.s.cards[c].defn == defn for c in e.s.zones[zone][p])


def _drive(rules, attacker, target, tap_late=None, attacker_player=1):
    """attacker（attacker_player 側）が target を直接攻撃する。
    tap_late=(owner, defn, min_turn, trigger_player) なら、
    trigger_player の最初の決定で turn >= min_turn の時に owner 側の
    そのクリーチャーをタップする。停止条件は墓地への移動で取る。"""
    e = setup(rules,
              {"bz": ["T1579"], "shield": ["T001"] * 5},
              {"bz": [attacker], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    state = {"attacked": 0, "tapped_late": False}
    for _ in range(600):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if tap_late and not state["tapped_late"] \
                and d.get("player") == tap_late[3] \
                and e.s.turn >= tap_late[2]:
            e.s.cards[_bz_cid(e, tap_late[0], tap_late[1])].tapped = True
            state["tapped_late"] = True
        if kind == "attack" and d.get("player") == attacker_player:
            want = f"attack:{attacker}:{target}"
            if want in keys:
                e.answer([keys.index(want)])
                state["attacked"] += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if _in_zone(e, "graveyard", 1 - attacker_player, attacker) \
                or _in_zone(e, "graveyard", attacker_player, attacker):
            break
        if _in_zone(e, "graveyard", 0, "T1579"):
            break
    return e, state


def test_pilot654_attacked_bonus_wins(rules):
    """攻撃されている間 +4000: 相手 T1544（3000）がタップした T1579
    を攻撃すると、T1579 は 6500 になって勝ち、T1544 は墓地へ行く。
    T1579 は場に残る。"""
    e, st = _drive(rules, "T1544", "T1579", tap_late=(0, "T1579", 2, 1))
    assert st["attacked"] == 1
    assert st["tapped_late"]
    assert _in_zone(e, "graveyard", 1, "T1544")
    assert _in_bz(e, 0, "T1579")


def test_pilot654_attacking_no_bonus(rules):
    """対照（攻撃中は付かない）: T1579（2500）がタップした相手 T1544
    （3000）を攻撃すると、T1579 は負けて墓地へ行く。T1544 は場に
    残る。"""
    e = setup(rules,
              {"bz": ["T1579"], "shield": ["T001"] * 5},
              {"bz": ["T1544"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    e.s.cards[_bz_cid(e, 1, "T1544")].tapped = True
    attacked = 0
    for _ in range(400):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d.get("player") == 0:
            if "attack:T1579:T1544" in keys:
                e.answer([keys.index("attack:T1579:T1544")])
                attacked += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if _in_zone(e, "graveyard", 0, "T1579"):
            break
    assert attacked == 1
    assert _in_zone(e, "graveyard", 0, "T1579")
    assert _in_bz(e, 1, "T1544")


def test_pilot654_no_bonus_without_attack(rules):
    """対照（攻撃されていない間は付かない）: T1579 が攻撃されずに
    ターンが進んでも、パワーは 2500 のままであることを、T1544 との
    直接バトルではなく攻撃側の勝敗で確認する。T1579 が T1445
    （2000）を攻撃して勝つ（2500 > 2000）。"""
    e = setup(rules,
              {"bz": ["T1579"], "shield": ["T001"] * 5},
              {"bz": ["T1445"], "shield": ["T001"] * 5},
              filler="T001", deck_size=20)
    e.s.cards[_bz_cid(e, 1, "T1445")].tapped = True
    attacked = 0
    for _ in range(400):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack" and d.get("player") == 0:
            if "attack:T1579:T1445" in keys:
                e.answer([keys.index("attack:T1579:T1445")])
                attacked += 1
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d["min"])))
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if _in_zone(e, "graveyard", 1, "T1445"):
            break
    assert attacked == 1
    assert _in_zone(e, "graveyard", 1, "T1445")
    assert _in_bz(e, 0, "T1579")
