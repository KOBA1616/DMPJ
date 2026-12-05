"""語彙パイロット第650弾: destroy_after_battle
（《戦艦男》「このターンにバトルした自分の闇のクリーチャーは、
バトルの後、勝っても自分の墓地に置かれる。」、pure 1件）。

新規語彙なし。既存部品の組み合わせで完結する。
- 起動型は partial 済みの modify（自分の闇クリーチャー全員に
  パワー+4000＋W・ブレイカー、end_of_turn。dm06-106 / dm07-002
  と同型の kind: activate＋cost: {tap: self}）。
- バトル後の破壊は、起動効果の中に delayed_trigger
  {when: {event: battle_end, subject: {owner: you,
  filter: {civs: [darkness], types: [creature]}}},
  effect: [destroy {select: {ref: event.subject}}], once: false}
  を置く（duration は既定の end_of_turn。dm07-001 の起動効果内
  delayed_trigger と同型）。battle_end は両参加者ぶん出る
  （combat.py）が、subject の owner/filter で自分の闇だけに絞る。
- destroy はマクロ（move to: graveyard reason: destroy）。
  負けた側は battle_end 時点で既に墓地にあり ref の世代が進んで
  いるため、select {ref: event.subject} は alive 判定で空になり
  何もしない（勝った側だけが破壊される）。dmc44-017（第211弾の
  battle_end trigger＋move 形）の同型。
- 起動型能力は攻撃決定の選択肢に出る（activate:{defn}:{gen}。
  第620弾）。攻撃決定ではまず起動を選び、その後で攻撃する。
踏み台: T1575 自身がコスト6・パワー5000。戦う闇クリーチャーは
T1445（闇・2000・バニラ）、T1544（闇・3000・バニラ）。対照は
T004（光・3000・ブロッカー）。負ける側の相手は T1532（闇・7000。
攻撃誘発は守備側では発火しない）。T001（自然・2000）。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1575 = ("このクリーチャーで攻撃するかわりに、タップして次の能力を使ってもよい。\n"
             "このターンが終わるまで、バトルゾーンにある自分の闇のクリーチャーすべてのパワーは+4000され、"
             "「W(ダブル)・ブレイカー」を得る。このターンにバトルした自分の闇のクリーチャーは、"
             "バトルの後、勝っても自分の墓地に置かれる。")

FORM_1575 = {
    "id": "T1575", "name": "戦艦男",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 6, "power": 5000,
    "races": ["ヘドリアン"],
    "mana": 1, "text": TEXT_1575,
    "abilities": [
        {"kind": "activate", "cost": {"tap": "self"},
         "effect": [
             {"op": "modify",
              "select": {"zone": "bz", "owner": "you",
                         "filter": {"civs": ["darkness"],
                                    "types": ["creature"]},
                         "count": "all"},
              "mod": {"power": 4000, "grant": ["double_breaker"]},
              "duration": "end_of_turn"},
             {"op": "delayed_trigger",
              "when": {"event": "battle_end",
                       "subject": {"owner": "you",
                                   "filter": {"civs": ["darkness"],
                                              "types": ["creature"]}}},
              "effect": [
                  {"op": "destroy",
                   "select": {"ref": "event.subject"}},
              ],
              "once": False},
         ]},
    ],
}

BATTLESHIP = "T1575"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot650_parse_and_skeleton():
    d = find(PROTO, "T1575")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1575
    parse_card(d, TABLES)


def test_pilot650_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_1575)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot650_invalid_forms():
    bad = {**FORM_1575,
           "abilities": [{**FORM_1575["abilities"][0],
                          "effect": [FORM_1575["abilities"][0]["effect"][0],
                                     {**FORM_1575["abilities"][0]["effect"][1],
                                      "once": "yes"}]}]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive(e, activate=False, attack_plan=(), stop=None, limit=400,
           activate_defn=BATTLESHIP, tap_late=None):
    """攻撃決定で activate:{activate_defn} を選んでから attack_plan に従う。
    チャージとメインは常に pass。choose_shields は min 枚選ぶ。
    tap_late は (trigger_player, owner, defn[, min_turn]): trigger_player の
    最初の決定が現れた時に owner の defn をタップする（相手ターン開始の
    アンタップを跨いでタップを残す時に使う。第648弾と同型）。"""
    state = {"attacked": 0, "activated": 0, "tapped_late": False}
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
        if kind == "attack" and d.get("player") == 0:
            act = [i for i, k in enumerate(keys)
                   if k.startswith(f"activate:{activate_defn}")]
            if activate and not state["activated"] and act:
                e.answer([act[0]])
                state["activated"] += 1
            elif state["attacked"] < len(attack_plan):
                p, atk, tgt = attack_plan[state["attacked"]]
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
        elif kind == "attack":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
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


def _ready(e, *defns):
    for p in (0, 1):
        for c in e.bz_tops(p):
            if e.s.cards[c].defn in defns:
                e.s.cards[c].entered_turn = -1


def test_pilot650_winner_destroyed_after_battle(rules):
    """起動後、闇の T1445（2000→6000）がタップした相手 T004
    （3000）を攻撃して勝つと、T004 は墓地へ行き、勝った T1445
    もバトルの後に墓地へ行く。T004 が墓地にあることが勝利
    （＝+4000）の証明で、T1445 が墓地にあることが遅延誘発の証明。"""
    e = setup(rules, {"bz": [BATTLESHIP, "T1445"],
                      "shield": ["T001"] * 5},
              {"bz": ["T004"], "shield": ["T001"] * 5},
              filler="T001")
    _ready(e, BATTLESHIP, "T1445")
    e.s.cards[_bz_cid(e, 1, "T004")].tapped = True
    st = _drive(e, activate=True,
                attack_plan=((0, "T1445", "T004"),),
                stop=lambda e: _in_zone(e, "graveyard", 0, "T1445"))
    assert st["activated"] == 1
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 1, "T004")  # 勝った証拠
    assert _in_zone(e, "graveyard", 0, "T1445")  # 勝っても墓地へ
    assert _in_zone(e, "bz", 0, BATTLESHIP)
    assert e.s.cards[_bz_cid(e, 0, BATTLESHIP)].tapped  # 起動コスト


def test_pilot650_breaker_grant(rules):
    """起動後、闇の T1544（3000→7000・W・ブレイカー）がプレイヤー
    を攻撃するとシールドを2枚ブレイクする。プレイヤー攻撃には
    バトルが無いため、T1544 は場に残る。"""
    e = setup(rules, {"bz": [BATTLESHIP, "T1544"],
                      "shield": ["T001"] * 5},
              {"bz": [], "shield": ["T001"] * 5},
              filler="T001")
    _ready(e, BATTLESHIP, "T1544")
    st = _drive(e, activate=True,
                attack_plan=((0, "T1544", "player"),),
                stop=lambda e: len(e.zlist("shield", 1)) == 3)
    assert st["activated"] == 1
    assert st["attacked"] == 1
    assert len(e.zlist("shield", 1)) == 3  # 2枚ブレイク
    assert _in_zone(e, "bz", 0, "T1544")


def test_pilot650_nondarkness_winner_stays(rules):
    """起動後も、闇でない T004（3000）がタップした相手 T001
    （2000）を攻撃して勝つと、T004 は場に残る。"""
    e = setup(rules, {"bz": [BATTLESHIP, "T004"],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    _ready(e, BATTLESHIP, "T004")
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = _drive(e, activate=True,
                attack_plan=((0, "T004", "T001"),),
                stop=lambda e: _in_zone(e, "graveyard", 1, "T001"))
    assert st["activated"] == 1
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 1, "T001")
    assert _in_zone(e, "bz", 0, "T004")  # 闇でないので残る
    assert _in_zone(e, "bz", 0, BATTLESHIP)


def test_pilot650_loser_no_crash(rules):
    """起動後、闇の T1445（6000）がタップした相手 T1532（7000）
    に負けても、既に墓地にある敗者への destroy は空振りして
    エラーにならず、T1532 は場に残る。"""
    e = setup(rules, {"bz": [BATTLESHIP, "T1445"],
                      "shield": ["T001"] * 5},
              {"bz": ["T1532"], "shield": ["T001"] * 5},
              filler="T001")
    _ready(e, BATTLESHIP, "T1445")
    e.s.cards[_bz_cid(e, 1, "T1532")].tapped = True
    st = _drive(e, activate=True,
                attack_plan=((0, "T1445", "T1532"),),
                stop=lambda e: e.s.turn >= 2)
    assert st["activated"] == 1
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 0, "T1445")  # 負けて墓地へ
    assert _in_zone(e, "bz", 1, "T1532")
    assert e.s.result is None  # ゲームは続いている


def test_pilot650_no_activation_winner_stays(rules):
    """対照: 起動しなければ、闇の T1544（3000）がタップした相手
    T001（2000）を攻撃して勝っても場に残る。"""
    e = setup(rules, {"bz": [BATTLESHIP, "T1544"],
                      "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    _ready(e, BATTLESHIP, "T1544")
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = _drive(e, activate=False,
                attack_plan=((0, "T1544", "T001"),),
                stop=lambda e: _in_zone(e, "graveyard", 1, "T001"))
    assert st["activated"] == 0
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 1, "T001")
    assert _in_zone(e, "bz", 0, "T1544")  # 起動していなければ残る
    assert not e.s.cards[_bz_cid(e, 0, BATTLESHIP)].tapped
