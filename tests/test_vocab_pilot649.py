"""語彙パイロット第649弾: battle_opponent_reference
（《アクア・カスケード》「このクリーチャーのバトル中、バトルして
いる相手クリーチャーは破壊されない。」、pure 1件）。

新規語彙なし。既存部品の組み合わせで完結する。
- 同じ家族のもう1件 dm24rp4-065 は第388弾（再変換ラウンド423）
  で battle_start 両面誘発＋modify 形で解消済み（第75弾の形）。
  こちらは battle_indestructible の付与版で、dmex11-017
  （火のクリーチャーとバトル中、破壊されない＝static
  battle_indestructible {opponent_filter}）の mod 側の先例と、
  第614弾（modify {battle_indestructible: true}＋
  duration: during_attack）の付与形を組み合わせる。
- 攻撃側の trigger（subject: self）は付けない。このクリーチャー
  は keywords: [cannot_attack]（「攻撃することができない」。
  keywords.yaml の cannot_attack、そのまま）で攻撃できないため、
  バトルは常に守備側でしか起きず、opponent: self の1誘発だけで
  全バトルを覆う。攻撃側を付けても到達不能な死に能力になる。
- 受け側の trigger は攻撃される場合とブロックする場合で同じ
  battle_start レコード（subject=攻撃側、opponent=self）になる
  ため、タップした相手クリーチャーへの直接攻撃のテストで
  形を覆い、ブロックのテストでブロック経路も確認する。
踏み台: T1574 自身がコスト2・パワー6000。相手クリーチャーは
T001（パワー2000）。対照は T004（パワー3000）が T001 を攻撃し
破壊する流れ。ブロック決定の key は bz:{defn}:{tapped} 形
（guard: はガードマン専用で、通常のブロック選択肢には出ない。
第609弾の _card_option 形）。攻撃決定の key は攻撃側の defn を使う。
攻撃できるクリーチャーがいないと攻撃決定自体が提示されない
（第635弾の教訓と同型）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1574 = ("ブロッカー(相手クリーチャーが攻撃する時、このクリーチャーをタップして、"
             "その攻撃を阻止してもよい。その後、その相手クリーチャーとバトルする)\n"
             "このクリーチャーは攻撃することができない。\n"
             "このクリーチャーのバトル中、バトルしている相手クリーチャーは破壊されない。")

FORM_1574 = {
    "id": "T1574", "name": "アクア・カスケード",
    "types": ["creature"], "civs": ["water"],
    "cost": 2, "power": 6000,
    "races": ["リキッド・ピープル", "ハンター"],
    "mana": 1, "text": TEXT_1574,
    "keywords": ["blocker", "cannot_attack"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "battle_start", "opponent": "self"},
         "effect": [
             {"op": "modify",
              "select": {"ref": "event.subject"},
              "mod": {"battle_indestructible": True},
              "duration": "during_attack"},
         ]},
    ],
}

CASCADE = "T1574"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot649_parse_and_skeleton():
    d = find(PROTO, "T1574")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1574
    parse_card(d, TABLES)


def test_pilot649_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_1574)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot649_invalid_forms():
    bad = {**FORM_1574,
           "abilities": [{**FORM_1574["abilities"][0],
                          "effect": [{**FORM_1574["abilities"][0]["effect"][0],
                                      "mod": {"battle_indestructible": "yes"}}]}]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive(e, attack_plan=(), stop=None, limit=400, tap_late=None,
           block_with=None):
    """attack_plan は (player, attacker_defn, target_defn|'player') の列。
    チャージとメインは常に pass。block_with が指定されれば block 決定で
    guard:{block_with} を選ぶ。tap_late は (trigger_player, owner, defn[,
    min_turn]): trigger_player の最初の決定が現れた時に owner の defn を
    タップする（相手ターン開始のアンタップを跨いでタップを残す時に使う）。
    """
    state = {"attacked": 0, "blocked": 0, "tapped_late": False}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if tap_late and not state["tapped_late"] \
                and d.get("player") == tap_late[0] \
                and e.s.turn >= (tap_late[3] if len(tap_late) > 3 else 1):
            state["tapped_late"] = True
            e.s.cards[_bz_cid(e, tap_late[1], tap_late[2])].tapped = True
        if kind == "block" and block_with:
            state["blocked"] += 1
            # 通常のブロック選択肢は bz:{defn}:{tapped} 形（guard: は
            # ガードマン専用）。部分一致で選ぶ。
            hit = [i for i, k in enumerate(keys) if block_with in k]
            e.answer([hit[0]] if hit else [keys.index("no_block")])
        elif kind == "attack" and state["attacked"] < len(attack_plan):
            p, atk, tgt = attack_plan[state["attacked"]]
            if d.get("player") == p:
                want = f"attack:{atk}:{tgt}"
                if want in keys:
                    e.answer([keys.index(want)])
                    state["attacked"] += 1
                elif "pass" in keys:
                    e.answer([keys.index("pass")])
                else:
                    e.answer(list(range(d.get("min", 0))))
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "choose_shields":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind in ("charge", "main"):
            e.answer([keys.index("pass")] if "pass" in keys else [0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def test_pilot649_attacked_creature_survives(rules):
    """受け側（直接攻撃）: 相手 T001（2000）がタップしたカスケード
    （6000）へ攻撃すると、T001 はバトルに負けるが破壊されず場に残る。
    カスケードも場に残り、誰も墓地へ行かない。"""
    e = setup(rules, {"bz": [CASCADE],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T001")].entered_turn = -1
    st = _drive(e, attack_plan=((1, "T001", CASCADE),),
                stop=lambda e: e.s.turn >= 3
                and _in_zone(e, "bz", 1, "T001"),
                tap_late=(1, 0, CASCADE))
    assert st["attacked"] == 1
    assert st["tapped_late"]
    assert _in_zone(e, "bz", 1, "T001")  # 負けたが破壊されず残る
    assert _in_zone(e, "bz", 0, CASCADE)
    assert not _in_zone(e, "graveyard", 1, "T001")
    assert not _in_zone(e, "graveyard", 0, CASCADE)


def test_pilot649_blocked_creature_survives(rules):
    """受け側（ブロック）: 相手 T001 がプレイヤーを攻撃し、カスケード
    でブロックすると、T001 はバトルに負けるが破壊されず場に残る。
    シールドは減らない。"""
    e = setup(rules, {"bz": [CASCADE],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T001")].entered_turn = -1
    st = _drive(e, attack_plan=((1, "T001", "player"),),
                stop=lambda e: e.s.turn >= 3
                and _in_zone(e, "bz", 1, "T001"),
                block_with=CASCADE)
    assert st["attacked"] == 1
    assert st["blocked"] == 1
    assert _in_zone(e, "bz", 1, "T001")  # 負けたが破壊されず残る
    assert _in_zone(e, "bz", 0, CASCADE)
    assert not _in_zone(e, "graveyard", 1, "T001")
    assert len(e.zlist("shield", 0)) == 5  # ブロックしたので割れない


def test_pilot649_control_destroyed_without_grant(rules):
    """対照: 付与の無い T004（3000）がタップした相手 T001（2000）を
    攻撃すると、T001 はバトルに負けて墓地へ行く。"""
    e = setup(rules, {"bz": ["T004"],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 0, "T004")].entered_turn = -1
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = _drive(e, attack_plan=((0, "T004", "T001"),),
                stop=lambda e: _in_zone(e, "graveyard", 1, "T001"))
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 1, "T001")
    assert _in_zone(e, "bz", 0, "T004")


def test_pilot649_cannot_attack_player(rules):
    """cannot_attack: 攻撃できるクリーチャーがいないため、自分の
    ターン1の攻撃決定自体が提示されない（第635弾の教訓と同型）。
    ターンが進んでもシールドは減らない。"""
    e = setup(rules, {"bz": [CASCADE],
                      "shield": ["T001"] * 5},
              {"bz": [], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 0, CASCADE)].entered_turn = -1
    seen_attack = False
    for _ in range(400):
        d = e.advance()
        assert d is not None, "決定が尽きた"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "attack" and d["player"] == 0:
            seen_attack = True
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if e.s.turn >= 2:
            break
    assert not seen_attack  # 攻撃決定自体が出ない
    assert len(e.zlist("shield", 1)) == 5
