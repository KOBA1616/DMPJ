"""語彙パイロット第655弾: battles_do_not_happen
（《海遊妖精アルメリア》「自分のアンタップしているクリーチャーの
バトルは行われない。」、pure 1件）。

新規語彙なし。既存部品の組み合わせで完結する。
- クリーチャー面: kind: replace + when {event: battle_start,
  opponent: {owner: you, filter: {tapped: false}}} + instead:
  [{op: cancel_attack}]。第682弾の battle_start 置換＋cancel_attack
  の確立形（S・マネーキ／宇宙 ロケットマンと同型）。置換の発生源は
  アルメリア自身の第三者観測で、_replacement は bz_tops を走査
  するため守備側（非active）のアルメリアが拾われる。単一候補・
  必須のため諮問は出ない（第635弾の教訓と同型）。
- 呪文面: modify {select: {zone: bz, owner: any, filter:
  {types: [creature]}, count: 2, up_to: true}, mod: {deny:
  [attack_player, attack_creature, block]}, duration:
  until_next_own_turn_start}（dm22ex1-106 の deny 3種＋
  until_next_own_turn_start と同型）。「このゲームに参加している
  プレイヤーの数まで」は2人対戦のエンジンでは2。
- 踏み台: T001（パワー2000）、対照は T004（パワー3000・ブロッカー）。
  マナは水の T1482。攻撃対象は既定ではタップしたクリーチャーだけ
  なので、アンタップした守備側への攻撃にはマッハファイターの
  T1582（出たターンにアンタップしたクリーチャーを攻撃できる）を
  相手ターン1に召喚して使う。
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

TEXT_1580 = "自分のアンタップしているクリーチャーのバトルは行われない。"

FORM_1580 = {
    "id": "T1580", "name": "海遊妖精アルメリア",
    "types": ["creature"], "civs": ["water"],
    "cost": 2, "power": 2000,
    "races": ["マジック・スノーフェアリー"],
    "mana": 1, "text": TEXT_1580,
    "abilities": [
        {"kind": "replace",
         "when": {"event": "battle_start",
                  "opponent": {"owner": "you",
                               "filter": {"tapped": False}}},
         "instead": [{"op": "cancel_attack"}]},
    ],
}

TEXT_1581 = ("S・トリガー（この呪文をシールドゾーンから手札に加える時、"
             "コストを支払わずにすぐ唱えてもよい）\n"
             "このゲームに参加しているプレイヤーの数まで、クリーチャーを"
             "選ぶ。次の自分のターンのはじめまで、それらは攻撃もブロックも"
             "できない。")

FORM_1581 = {
    "id": "T1581", "name": "「海中でなんだか歌が聞こえるね!!」",
    "types": ["spell"], "civs": ["water"],
    "cost": 4, "mana": 1, "text": TEXT_1581,
    "keywords": ["s_trigger"],
    "spell": [
        {"op": "modify",
         "select": {"zone": "bz", "owner": "any",
                    "filter": {"types": ["creature"]},
                    "count": 2, "up_to": True},
         "mod": {"deny": ["attack_player", "attack_creature", "block"]},
         "duration": "until_next_own_turn_start"},
    ],
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot655_parse_and_skeleton():
    d = find(PROTO, "T1580")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1580
    parse_card(d, TABLES)


def test_pilot655_spell_parse_and_skeleton():
    d = find(PROTO, "T1581")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1581
    parse_card(d, TABLES)


def test_pilot655_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (pathlib.Path(__file__).resolve().parent.parent
         / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1580, FORM_1581):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot655_invalid_forms():
    # when の opponent フィルタに未知キーを入れても parse は DefError を
    # 出さないため（第630弾の教訓）、invalid form は opponent の文字列形で
    # 検出する。
    bad = copy.deepcopy(FORM_1580)
    bad["abilities"][0]["when"]["opponent"] = "nonsense"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_1581)
    bad2["spell"][0]["duration"] = "forever"
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive(e, attack_plan=(), stop=None, limit=400, tap_late=None,
           play=None):
    """attack_plan は (player, attacker_defn, target_defn|'player') の列。
    チャージとメインは常に pass（play が (player, key) ならその
    プレイヤーのメイン決定でそのカードを出す）。ブロック決定は
    no_block。置換の諮問は単一候補・必須のため出ない想定だが、
    出た場合は replace を選ぶ。tap_late は (trigger_player, owner,
    defn[, min_turn]): trigger_player の最初の決定が現れた時に
    owner の defn をタップする（第648弾の確立形）。"""
    state = {"attacked": 0, "choose_cards": 0,
             "choose_replacement": 0, "choose_shields": 0,
             "tapped_late": False, "played": False}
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
        if kind == "main" and play is not None and not state["played"] \
                and d.get("player") == play[0] and play[1] in keys:
            state["played"] = True
            e.answer([keys.index(play[1])])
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
        elif kind == "block":
            e.answer([keys.index("no_block")])
        elif kind == "choose_replacement":
            state["choose_replacement"] += 1
            hit = [i for i, k in enumerate(keys) if k.startswith("replace:")]
            e.answer([hit[0]] if hit else [keys.index("decline")])
        elif kind == "choose_cards":
            state["choose_cards"] += 1
            e.answer([0])
        elif kind == "choose_shields":
            state["choose_shields"] += 1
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


def test_pilot655_untapped_defender_no_battle(rules):
    """相手がアンタップした自分の T004（3000）へ攻撃すると、バトルは
    行われない（両者とも場に残り、誰も破壊されず、シールドも減らない）。
    攻撃対象は既定ではタップしたクリーチャーだけなので、攻撃側は
    出たターンにアンタップしたクリーチャーを攻撃できるマッハファイター
    の T1582 を相手ターン1に召喚して使う。"""
    e = setup(rules, {"bz": ["T1580", "T004"],
                      "shield": ["T001"] * 5},
              {"hand": ["T1582"], "mana": ["T1482"] * 2,
               "shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, attack_plan=((1, "T1582", "T004"),),
                stop=lambda e: e.s.turn >= 3,
                play=(1, "play:T1582"))
    assert st["played"]
    assert st["attacked"] == 1
    assert st["choose_replacement"] == 0  # 単一候補・必須のため諮問なし
    assert _in_zone(e, "bz", 0, "T1580")
    assert _in_zone(e, "bz", 0, "T004")
    assert _in_zone(e, "bz", 1, "T1582")
    assert not _in_zone(e, "graveyard", 0, "T004")
    assert not _in_zone(e, "graveyard", 1, "T1582")
    assert len(e.zlist("shield", 0)) == 5
    assert len(e.zlist("shield", 1)) == 5
    assert e.s.cards[_bz_cid(e, 1, "T1582")].tapped  # 攻撃したのでタップ


def test_pilot655_tapped_defender_battle_happens(rules):
    """対照: 守備側の T004 がタップしていると、バトルは通常どおり
    行われ、T001（2000）は T004（3000）に負けて墓地へ行く。"""
    e = setup(rules, {"bz": ["T1580", "T004"],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T001")].entered_turn = -1
    st = _drive(e, attack_plan=((1, "T001", "T004"),),
                stop=lambda e: _in_zone(e, "graveyard", 1, "T001"),
                tap_late=(1, 0, "T004"))
    assert st["attacked"] == 1
    assert st["tapped_late"]
    assert st["choose_replacement"] == 0
    assert _in_zone(e, "graveyard", 1, "T001")
    assert _in_zone(e, "bz", 0, "T004")


def test_pilot655_armeria_herself_untapped_no_battle(rules):
    """アルメリア自身がアンタップで攻撃されても、バトルは行われない。
    攻撃側はマッハファイターの T1582（上記と同型）。"""
    e = setup(rules, {"bz": ["T1580"],
                      "shield": ["T001"] * 5},
              {"hand": ["T1582"], "mana": ["T1482"] * 2,
               "shield": ["T001"] * 5},
              filler="T001")
    st = _drive(e, attack_plan=((1, "T1582", "T1580"),),
                stop=lambda e: e.s.turn >= 3,
                play=(1, "play:T1582"))
    assert st["played"]
    assert st["attacked"] == 1
    assert st["choose_replacement"] == 0
    assert _in_zone(e, "bz", 0, "T1580")
    assert _in_zone(e, "bz", 1, "T1582")
    assert not _in_zone(e, "graveyard", 0, "T1580")
    assert not _in_zone(e, "graveyard", 1, "T1582")


def test_pilot655_direct_attack_no_replacement(rules):
    """対照: プレイヤーへの直接攻撃ではバトルが発生しないため
    置換は発火せず、シールドが1枚ブレイクする。"""
    e = setup(rules, {"bz": ["T1580", "T004"],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T001")].entered_turn = -1
    st = _drive(e, attack_plan=((1, "T001", "player"),),
                stop=lambda e: len(e.zlist("shield", 0)) == 4)
    assert st["attacked"] == 1
    assert st["choose_replacement"] == 0
    assert _in_zone(e, "bz", 0, "T1580")
    assert _in_zone(e, "bz", 0, "T004")
    assert _in_zone(e, "bz", 1, "T001")
    assert len(e.zlist("shield", 0)) == 4


def _drive_spell(e, stop=None, limit=500):
    """呪文面の専用ドライバ。攻撃計画は順に試し、選択肢に無い
    攻撃（禁止されている攻撃）は飛ばして次を試す。選ばれた2体を
    記録し、消費された計画だけを数える。"""
    plan = [(1, "T004", "player"), (1, "T002", "player"),
            (0, "T001", "player")]
    consumed = [False, False, False]
    state = {"played": False, "choose_cards": 0, "consumed": consumed}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "main" and d.get("player") == 0:
            if "play:T1581" in keys and not state["played"]:
                e.answer([keys.index("play:T1581")])
                state["played"] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "attack":
            hit = None
            for i, (p, atk, tgt) in enumerate(plan):
                if not consumed[i] and d.get("player") == p \
                        and f"attack:{atk}:{tgt}" in keys:
                    hit = i
                    break
            if hit is not None:
                e.answer([keys.index(f"attack:{plan[hit][1]}:{plan[hit][2]}")])
                consumed[hit] = True
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "block":
            e.answer([keys.index("no_block")])
        elif kind == "choose_cards":
            state["choose_cards"] += 1
            want = [i for i, k in enumerate(keys)
                    if "T001" in k or "T004" in k]
            e.answer(want[:2])
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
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


def test_pilot655_spell_denies_attack_until_next_turn(rules):
    """呪文面: 選んだ2体（自分の T001 と相手の T004）は次の自分の
    ターンのはじめまで攻撃できない。選ばれなかった相手の T002 は
    攻撃でき、自分のターン2のはじめに禁止が切れて自分の T001 も
    攻撃できる。"""
    e = setup(rules,
              {"hand": ["T1581"], "mana": ["T1482"] * 4,
               "bz": ["T001"], "shield": ["T001"] * 5},
              {"bz": ["T004", "T002"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 0, "T001")].entered_turn = -1
    e.s.cards[_bz_cid(e, 1, "T002")].entered_turn = -1
    e.s.cards[_bz_cid(e, 1, "T004")].entered_turn = -1
    st = _drive_spell(e, stop=lambda e: len(e.zlist("shield", 1)) == 4)
    assert st["played"]
    assert st["choose_cards"] == 1  # 2体を選ぶ決定が1回
    assert st["consumed"] == [False, True, True]  # T004 は攻撃できず
    assert len(e.zlist("shield", 0)) == 4  # T002 の攻撃で1枚ブレイク
    assert len(e.zlist("shield", 1)) == 4  # ターン2の T001 の攻撃で1枚
    assert _in_zone(e, "bz", 1, "T004")
    assert _in_zone(e, "bz", 1, "T002")
    assert _in_zone(e, "bz", 0, "T001")
