"""語彙パイロット第562弾: last_shield_trigger（自分の最後のシールドが
ブレイクされた時の誘発）。

新規語彙は足さない: 「自分のシールドの最後の１枚がブレイクされた時」
は trigger {when: {event: break, player: you},
if: {cmp: [{count: {zone: shield, owner: you}}, ==, 0]}} で表す
（break 誘発は確立形。ブレイクされた盾は手札へ移った後に誘発が
解決されるため、残りシールド0の照合が「最後の１枚」を拾う）。
効果「相手のクリーチャーをすべてタップし、次の相手のターンのはじめに
アンタップされない」は op tap {select: count: all, no_untap_next: true}
の確立形（no_untap_next は第539弾のフリーズ印と同機構）。
進化元「光のコマンド」は evolve_from {civs: [light],
race_has: コマンド}（dmr19-s08 の race_has: コマンドと同系）。
- T1476 バラディオス型: dmx26-v01 聖霊龍王 バラディオスと同形。
- T1477 進化元役: 光のエンジェル・コマンド。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1476 = ("進化：自分の光のコマンド１体の上に置く。\n"
             "ブロッカー\n"
             "T・ブレイカー\n"
             "このクリーチャーがバトルゾーンに出た時、または自分の"
             "シールドの最後の１枚がブレイクされた時、バトルゾーンに"
             "ある相手のクリーチャーをすべてタップする。次の相手の"
             "ターンのはじめに、そのクリーチャーはアンタップされない。")

_TAP_ALL = {"op": "tap",
            "select": {"zone": "bz", "owner": "opp",
                       "filter": {"types": ["creature"]},
                       "count": "all"},
            "no_untap_next": True}

FORM_1476 = {
    "id": "T1476", "name": "T1476 バラディオス型",
    "types": ["creature", "evolution"], "civs": ["light"], "cost": 8,
    "power": 12000, "races": ["エンジェル・コマンド・ドラゴン"],
    "mana": 1, "keywords": ["blocker", "triple_breaker"],
    "evolve_from": {"civs": ["light"], "race_has": "コマンド"},
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [dict(_TAP_ALL)]},
        {"kind": "trigger",
         "when": {"event": "break", "player": "you"},
         "if": {"cmp": [{"count": {"zone": "shield", "owner": "you"}},
                        "==", 0]},
         "effect": [dict(_TAP_ALL)]}],
    "text": TEXT_1476,
}


def test_pilot562_parse_and_skeleton():
    d = find(PROTO, "T1476")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1476
    parse_card(d, TABLES)


def _tapped(e, cids):
    return [e.s.cards[c].tapped for c in cids]


def test_pilot562_cip_taps_all_and_freezes(rules):
    """進化で出した時、相手のクリーチャーすべてがタップし、
    次の相手のターンのはじめにもアンタップされない。"""
    e = setup(rules, {"bz": ["T1477"], "hand": ["T1476"],
                      "mana": ["T1476"] * 8, "shield": ["T001"] * 5},
              {"bz": ["T001", "T001"], "shield": ["T001"] * 5})
    foes = list(e.bz_tops(1))
    assert len(foes) == 2
    assert _tapped(e, foes) == [False, False]
    played = False
    saw_p1_turn = False
    for _ in range(300):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if played and d["player"] == 1:
            saw_p1_turn = True
            break               # 相手ターン開始（アンタップステップ後）
        if not played and d["kind"] == "main" \
                and "play:T1476" in keys:
            e.answer([keys.index("play:T1476")])
            played = True
        elif d["kind"] in ("choose_evo_source", "pay_mana",
                           "choose_cards"):
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert played and saw_p1_turn
    assert _tapped(e, foes) == [True, True]   # タップしたまま


def _drive_break(e, attacks=1):
    """相手が attacks 回だけ攻撃して最後の盾を割るまで進める。
    戻り値: 攻撃が起きたか。"""
    attacked = 0
    for _ in range(400):
        d = e.advance()
        if d is None:
            return False
        keys = [o["key"] for o in d["options"]]
        if attacked and len(e.zlist("shield", 0)) == 0 \
                and d["kind"] == "charge":
            return True         # ブレイク解決後の最初の決定
        if d["kind"] == "attack" and d["player"] == 1 \
                and attacked < attacks \
                and any(k.startswith("attack:T001:player")
                        for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if k.startswith("attack:T001:player"))])
            attacked += 1
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    return False


def test_pilot562_last_shield_break_taps_all(rules):
    """最後の１枚がブレイクされると、相手全員がタップする。"""
    e = setup(rules, {"bz": ["T1476"], "shield": ["T001"]},
              {"bz": ["T001", "T001"], "shield": ["T001"] * 5})
    foes = list(e.bz_tops(1))
    assert len(foes) == 2
    assert _drive_break(e)
    assert len(e.zlist("shield", 0)) == 0
    # 攻撃した1体は当然タップ。攻撃していない1体もタップしていれば
    # 最終シールド誘発が効いている
    assert _tapped(e, foes) == [True, True]


def test_pilot562_non_last_shield_break_no_trigger(rules):
    """対照: シールドが残るブレイクでは誘発しない。"""
    e = setup(rules, {"bz": ["T1476"], "shield": ["T001", "T001"]},
              {"bz": ["T001", "T001"], "shield": ["T001"] * 5})
    foes = list(e.bz_tops(1))
    done = False
    attacked = False
    for _ in range(400):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if len(e.zlist("shield", 0)) == 1 and d["kind"] == "charge" \
                and d["player"] == 0:
            done = True
            break               # ブレイク解決後、自分のターン開始
        if d["kind"] == "attack" and d["player"] == 1 \
                and not attacked \
                and any(k.startswith("attack:T001:player")
                        for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if k.startswith("attack:T001:player"))])
            attacked = True
        elif d["kind"] == "block" and "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif d["kind"] == "choose_shields":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    assert done
    assert len(e.zlist("shield", 0)) == 1
    tapped = _tapped(e, foes)
    assert tapped.count(True) == 1   # 攻撃した1体だけ（誘発なし）
