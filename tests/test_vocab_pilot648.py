"""語彙パイロット第648弾: battle_replacement
（《宇宙 ロケットマン》「このクリーチャーがバトルする時、かわりに
自分のクリーチャーを１体手札に戻す。」、pure 1件）。

新規語彙なし。既存部品の組み合わせ＋小さなエンジン変更で完結する。
- バトル置換の確立形は kind: replace + when {event: battle_start}
  （S・マネーキ dmx22b-106 の登録先例と同型。攻撃側は subject: self、
  受け側は opponent: self の2つ）。
- バトルを「かわりに」置き換えるため、instead には手札に戻す move
  だけでなく op: cancel_attack（第251弾の登録済み op）も入れる。
- エンジン変更（第682弾）: dmsim/engine/events.py の h_battle_run が
  攻撃タスクの cancelled 印を見るようにした。従来は battle_run が
  バトラーの生存だけを見ていたため、置換でバトラー以外を戻すと
  バトルが実行されてしまった（S・マネーキはジャンケンでバトラーを
  破壊するため従来形でも止まっていた）。cancel_attack は置換の
  instead 実行時に攻撃タスクへ印を付け、h_attack の再開時は
  既に attack_end を出す。battle_run がその印を見ることで、
  バトラー以外を戻した場合もバトルが起きない。
- 戻す対象の選択は move {select: {zone: bz, owner: you,
  filter: {types: [creature]}, count: 1}, to: hand, reason: return}。
  候補が1枚（自身のみ）の時は ask が決定を出さず自動適用される
  （第635弾の教訓と同型）。
踏み台: T1573 自身がコスト2・パワー4000。相手クリーチャーは
タップした T001（第640/646弾の確立形で tapped=True を直接設定）。
攻撃決定の key は attack:T1573:T001 / attack:T1573:player 形。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1573 = "このクリーチャーがバトルする時、かわりに自分のクリーチャーを１体手札に戻す。"

_REPLACE = {
    "instead": [
        {"op": "move",
         "select": {"zone": "bz", "owner": "you",
                    "filter": {"types": ["creature"]}, "count": 1},
         "to": "hand", "reason": "return"},
        {"op": "cancel_attack"},
    ],
}

FORM_1573 = {
    "id": "T1573", "name": "宇宙 ロケットマン",
    "types": ["creature"], "civs": ["water"],
    "cost": 2, "power": 4000,
    "races": ["リキッド・ピープル閃", "侵略者"],
    "mana": 1, "text": TEXT_1573,
    "abilities": [
        {"kind": "replace",
         "when": {"event": "battle_start", "subject": "self"},
         **_REPLACE},
        {"kind": "replace",
         "when": {"event": "battle_start", "opponent": "self"},
         **_REPLACE},
    ],
}

ROCKET = "T1573"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot648_parse_and_skeleton():
    d = find(PROTO, "T1573")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1573
    parse_card(d, TABLES)


def test_pilot648_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_1573)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot648_invalid_forms():
    bad = {**FORM_1573,
           "abilities": [{**FORM_1573["abilities"][0],
                          "instead": [{**FORM_1573["abilities"][0]["instead"][0],
                                       "to": "void"},
                                      FORM_1573["abilities"][0]["instead"][1]]}]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive(e, attack_plan=(), stop=None, limit=400, pick_defn=None,
           tap_late=None):
    """attack_plan は (player, attacker_defn, target_defn|'player') の列。
    チャージとメインは常に pass。choose_cards は pick_defn を含む
    選択肢があればそれを、なければ先頭を選ぶ。置換の諮問は
    単一候補・必須のため出ない想定だが、出た場合は replace を選ぶ。
    tap_late は (trigger_player, owner, defn[, min_turn]): trigger_player の
    最初の決定が現れた時に owner の defn をタップする。min_turn を
    付けるとそのターン以降の最初の決定でタップする（相手ターン開始の
    アンタップを跨いでタップを残す時に使う）。
    """
    state = {"attacked": 0, "choose_cards": 0,
             "choose_replacement": 0, "choose_shields": 0,
             "tapped_late": False}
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
        if kind == "attack" and state["attacked"] < len(attack_plan):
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
        elif kind == "choose_replacement":
            state["choose_replacement"] += 1
            hit = [i for i, k in enumerate(keys) if k.startswith("replace:")]
            e.answer([hit[0]] if hit else [keys.index("decline")])
        elif kind == "choose_cards":
            state["choose_cards"] += 1
            hit = [i for i, k in enumerate(keys)
                   if pick_defn and pick_defn in k]
            e.answer([hit[0]] if hit else [0])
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


def test_pilot648_battle_replaced_returns_other_creature(rules):
    """攻撃側の置換: ロケットマンがタップした相手クリーチャーへ攻撃
    すると、バトルの代わりに自分の別クリーチャーが手札に戻り、
    バトルは起きない（両者とも場に残り、誰も破壊されない）。"""
    e = setup(rules, {"bz": [ROCKET, "T001"],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 0, ROCKET)].entered_turn = -1
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = _drive(e, attack_plan=((0, ROCKET, "T001"),),
                stop=lambda e: _in_zone(e, "hand", 0, "T001"),
                pick_defn="T001")
    assert st["attacked"] == 1
    assert st["choose_cards"] == 1  # 戻す1体を選ぶ決定が出る
    assert st["choose_replacement"] == 0  # 単一候補・必須のため諮問なし
    assert _in_zone(e, "hand", 0, "T001")  # 別クリーチャーが手札へ
    assert _in_zone(e, "bz", 0, ROCKET)  # ロケットマンは場に残る
    assert _in_zone(e, "bz", 1, "T001")  # 相手も場に残る
    assert not _in_zone(e, "graveyard", 0, "T001")
    assert not _in_zone(e, "graveyard", 1, "T001")
    assert len(e.zlist("shield", 1)) == 5  # シールドは減らない


def test_pilot648_battle_replaced_returns_self(rules):
    """自分のクリーチャーが自身だけの時、候補1枚のため決定は出ず
    自動で自身が手札に戻り、バトルは起きない。"""
    e = setup(rules, {"bz": [ROCKET],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 0, ROCKET)].entered_turn = -1
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = _drive(e, attack_plan=((0, ROCKET, "T001"),),
                stop=lambda e: _in_zone(e, "hand", 0, ROCKET))
    assert st["attacked"] == 1
    assert st["choose_cards"] == 0  # 候補1枚のため決定が出ない
    assert st["choose_replacement"] == 0
    assert _in_zone(e, "hand", 0, ROCKET)
    assert _in_zone(e, "bz", 1, "T001")
    assert not _in_zone(e, "graveyard", 1, "T001")
    assert len(e.zlist("shield", 1)) == 5


def test_pilot648_blocked_battle_replaced(rules):
    """受け側の置換: 相手クリーチャーがタップしたロケットマンへ攻撃
    すると、バトルの代わりに自分の別クリーチャーが手札に戻り、
    バトルは起きない。"""
    e = setup(rules, {"bz": [ROCKET, "T001"],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    # ロケットマンのタップは setup 直後に付けると自分のターン1開始の
    # アンタップで消えるため、相手ターン開始後にドライバが付ける。
    e.s.cards[_bz_cid(e, 1, "T001")].entered_turn = -1
    st = _drive(e, attack_plan=((1, "T001", ROCKET),),
                stop=lambda e: _in_zone(e, "hand", 0, "T001"),
                pick_defn="T001", tap_late=(1, 0, ROCKET))
    assert st["attacked"] == 1
    assert st["tapped_late"]
    assert st["choose_cards"] == 1
    assert st["choose_replacement"] == 0
    assert _in_zone(e, "hand", 0, "T001")
    assert _in_zone(e, "bz", 0, ROCKET)
    assert _in_zone(e, "bz", 1, "T001")
    assert not _in_zone(e, "graveyard", 0, ROCKET)
    assert not _in_zone(e, "graveyard", 1, "T001")
    assert len(e.zlist("shield", 0)) == 5


def test_pilot648_direct_attack_no_replacement(rules):
    """対照: プレイヤーへの直接攻撃ではバトルが発生しないため
    置換は発火せず、何も手札に戻らない。シールドは1枚ブレイクする。"""
    e = setup(rules, {"bz": [ROCKET, "T001"],
                      "shield": ["T001"] * 5},
              {"bz": [], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 0, ROCKET)].entered_turn = -1
    st = _drive(e, attack_plan=((0, ROCKET, "player"),),
                stop=lambda e: len(e.zlist("shield", 1)) == 4)
    assert st["attacked"] == 1
    assert st["choose_cards"] == 0
    assert st["choose_replacement"] == 0
    assert _in_zone(e, "bz", 0, "T001")  # 別クリーチャーは場に残る
    assert _in_zone(e, "bz", 0, ROCKET)
    assert len(e.zlist("shield", 1)) == 4
    assert len(e.zlist("hand", 1)) == 1  # ブレイクしたシールドが手札へ
