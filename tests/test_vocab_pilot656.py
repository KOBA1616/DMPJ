"""第656弾 battle_evolution（dmr20-026 聖霊龍王 プロテジェレ）の語彙パイロット。

対象: 自分の光のクリーチャーがブロックした時または攻撃された時、
手札にあるこのクリーチャーをそのクリーチャーの上に置いてもよい。
進化―自分の光のクリーチャー１体の上に置く。W・ブレイカー。

- 確立形（S級侵略の declare＋invade を流用）: kind: declare, zone: hand
  の2能力。ブロック窓は when {event: block, subject: {owner: you,
  filter: {civs: [light]}}}＋invade onto {ref: event.subject}、
  攻撃窓は when {event: attack, target: {owner: you, filter:
  {civs: [light]}}}＋invade onto {ref: event.target}。
  どちらも effect は may [invade ...]。
- エンジン変更（第656弾、dmsim/engine/events.py _stack と
  rust/dmcore/src/engine.rs の stack 相当）: 攻撃中のクリーチャーが
  進化しても攻撃は続く（801.2a）が、従来は attacker の参照だけを
  更新し target は更新していなかった。防御側（攻撃先）が進化すると
  _battle が下のカードのパワーで判定し、敗者移動が下のカードだけを
  外してしまう。target も新しい参照へ更新する。
- 踏み台: T1446（光・コスト2・パワー2000）、T1584（光ブロッカー・
  コスト2・パワー2000）、攻撃側は T001（パワー2000）。マナは水の
  T1482。シナリオは自分のターン1の charge 決定から始まる。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
TABLES = load_tables()

FORM_1583 = {
    "id": "T1583", "name": "聖霊龍王 プロテジェレ型",
    "types": ["creature", "evolution"], "civs": ["light"],
    "cost": 4, "power": 6000,
    "races": ["エンジェル・コマンド・ドラゴン", "革命軍"], "mana": 1,
    "text": ("進化―自分の光のクリーチャー１体の上に置く。自分の光の"
             "クリーチャーがブロックした時または攻撃された時、手札にある"
             "このクリーチャーをそのクリーチャーの上に置いてもよい。"
             "W・ブレイカー（このクリーチャーはシールドを２つブレイクする）"),
    "evolve_from": {"civs": ["light"], "types": ["creature"]},
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "declare", "zone": "hand",
         "when": {"event": "block",
                  "subject": {"owner": "you",
                              "filter": {"civs": ["light"]}}},
         "effect": [{"op": "may",
                     "body": [{"op": "invade",
                               "onto": {"ref": "event.subject"}}]}]},
        {"kind": "declare", "zone": "hand",
         "when": {"event": "attack",
                  "target": {"owner": "you",
                             "filter": {"civs": ["light"]}}},
         "effect": [{"op": "may",
                     "body": [{"op": "invade",
                               "onto": {"ref": "event.target"}}]}]},
    ],
    "source": {"official": "pilot656", "review": "synthetic"},
}


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot656_parse_and_skeleton(rules):
    d = parse_card(copy.deepcopy(FORM_1583), TABLES)
    # double_breaker はキーワード展開で static（breaks: 2）を先頭に
    # 追加するため、能力は計3つで declare は2つ。
    assert len(d.abilities) == 3
    assert d.abilities[0]["kind"] == "static"
    assert d.abilities[0].get("keyword") == "double_breaker"
    decls = [a for a in d.abilities if a["kind"] == "declare"]
    assert len(decls) == 2
    assert d.abilities[1]["when"]["event"] == "block"
    assert d.abilities[2]["when"]["event"] == "attack"
    assert d.face(0).evolve_from == {"civs": ["light"],
                                     "types": ["creature"]}
    assert "double_breaker" in d.face(0).keywords


def test_pilot656_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1583)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot656_invalid_forms():
    bad = copy.deepcopy(FORM_1583)
    bad["abilities"][1]["when"]["event"] = "frobnicate"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1583)
    bad["abilities"][0]["effect"][0]["body"][0]["onto"] = 123
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _under_top(e, defn):
    """defn のカードの下になっているカードの defn を返す（無ければ None）。
    e.s.cards は cid を添字とする Card のリスト。"""
    card = next((c for c in e.s.cards if c.defn == defn), None)
    if card is None:
        return None
    under = card.under
    return e.s.cards[under[0]].defn if under else None


def _drive(e, attack_plan=(), stop=None, limit=500, declare=(),
           tap_late=None):
    """attack_plan は (player, attacker_defn, target_defn|'player') の列。
    declare は (player, key_prefix) の列。declare 決定では該当する
    declare 選択肢を選び、may は yes、ブロック決定は no_block。
    チャージとメインは常に pass。tap_late は (trigger_player, owner,
    defn[, min_turn]): trigger_player の最初の決定が現れた時に owner
    の defn をタップする（第648弾の確立形。setup 直後のタップ設定は
    ターン1開始のアンタップで消えるため）。"""
    state = {"attacked": 0, "declared": 0, "may_yes": 0,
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
        if kind.startswith("declare"):
            hit = None
            for p, prefix in declare:
                if d.get("player") == p:
                    hit = [i for i, k in enumerate(keys)
                           if k.startswith(prefix)]
                    break
            if hit:
                state["declared"] += 1
                e.answer(hit)
            else:
                e.answer([])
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
            want = [i for i, k in enumerate(keys)
                    if k.startswith("bz:T1584")]
            e.answer(want if want else [keys.index("no_block")])
        elif kind == "choose_cards":
            e.answer(list(range(d.get("min", 0))))
        elif kind == "choose_shields":
            e.answer(list(range(d.get("min", 0))))
        elif kind == "yes_no":
            state["may_yes"] += 1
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


def test_pilot656_attack_window_invade(rules):
    """攻撃窓: 相手の T001 がタップした自分の光 T1446 へ攻撃すると、
    攻撃宣言窓（非ターン・プレイヤー）で手札の T1583 を宣言でき、
    may で T1446 の上に重なる。バトルは T1583（6000）対 T001（2000）
    で行われ、攻撃側が破壊される。T1446 は下に残る。
    target 参照の更新（第656弾のエンジン変更）がないと、バトルは
    2000 対 2000 になり両者とも破壊される。"""
    e = setup(rules,
              {"bz": ["T1446"], "hand": ["T1583"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T001")].entered_turn = -1
    st = _drive(e, attack_plan=((1, "T001", "T1446"),),
                stop=lambda e: e.s.turn >= 3,
                declare=((0, "declare:T1583:2"),),
                tap_late=(1, 0, "T1446", 2))
    assert st["attacked"] == 1
    assert st["declared"] == 1
    assert st["may_yes"] == 1
    assert _in_zone(e, "bz", 0, "T1583")
    assert _under_top(e, "T1583") == "T1446"
    assert not _in_zone(e, "hand", 0, "T1583")
    assert _in_zone(e, "graveyard", 1, "T001")
    assert not _in_zone(e, "graveyard", 0, "T1583")
    assert len(e.zlist("shield", 0)) == 5
    assert len(e.zlist("shield", 1)) == 5


def test_pilot656_block_window_invade(rules):
    """ブロック窓: 相手の T001 が自分へ直接攻撃し、自分の光ブロッカー
    T1584 でブロックすると、ブロック宣言窓で手札の T1583 を宣言でき、
    may で T1584 の上に重なる。バトルは T1583（6000）対 T001（2000）
    で行われ、攻撃側が破壊される。"""
    e = setup(rules,
              {"bz": ["T1584"], "hand": ["T1583"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T001")].entered_turn = -1
    st = _drive(e, attack_plan=((1, "T001", "player"),),
                stop=lambda e: e.s.turn >= 3,
                declare=((0, "declare:T1583:1"),))
    assert st["attacked"] == 1
    assert st["declared"] == 1
    assert st["may_yes"] == 1
    assert _in_zone(e, "bz", 0, "T1583")
    assert _under_top(e, "T1583") == "T1584"
    assert not _in_zone(e, "hand", 0, "T1583")
    assert _in_zone(e, "graveyard", 1, "T001")
    assert not _in_zone(e, "graveyard", 0, "T1583")
    assert len(e.zlist("shield", 0)) == 5
    assert len(e.zlist("shield", 1)) == 5


def test_pilot656_non_light_target_no_declare(rules):
    """対照: 攻撃されたのが光以外の自分のクリーチャー（闇の T1445）
    なら、declare 決定自体が出ず、T1583 は手札に残る。バトルは
    通常どおり T1445（2000）対 T001（2000）で行われ、両者とも
    破壊される。"""
    e = setup(rules,
              {"bz": ["T1445"], "hand": ["T1583"],
               "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T001")].entered_turn = -1
    st = _drive(e, attack_plan=((1, "T001", "T1445"),),
                stop=lambda e: e.s.turn >= 3,
                declare=((0, "declare:T1583:2"),),
                tap_late=(1, 0, "T1445", 2))
    assert st["attacked"] == 1
    assert st["declared"] == 0
    assert st["may_yes"] == 0
    assert _in_zone(e, "hand", 0, "T1583")
    assert _in_zone(e, "graveyard", 0, "T1445")
    assert _in_zone(e, "graveyard", 1, "T001")
    assert len(e.zlist("shield", 0)) == 5
