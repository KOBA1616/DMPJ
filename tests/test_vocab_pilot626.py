"""語彙パイロット第626弾: battle_win_while_attacking
（《ガイアール・アバレ・カイザー》「自分のハンターが攻撃して
バトルに勝った時、このクリーチャーをアンタップし、相手の
シールドをひとつ選ぶ。相手はそのシールドを自身の手札に加える」、
pure 1件）。

新規語彙: when の attacking フラグ（battle_win レコードに
勝者が攻撃側かどうかを載せる）。
- combat.py _battle: battle_win レコードに "attacking": r == x
  を追加（x が攻撃側）。battle_lose には付けない。
- events.py _match_when: when の attacking: bool を
  rec["attacking"] と照合（battle / blocked と同型）。
- defs.py Checker.when: attacking は bool のみ。
- schema.py の when に attacking: boolean を追加し、
  card.schema.json を再生成（差分3行）。
- Rust はレコード発行のみ同期（rust/dmcore/src/engine.rs の
  battle_win 生成に "attacking": r == x を追加。ビルドなし）。
  Rust の when_match は blocked / battle / turn_draw 等の
  真偽フラグを従来から照合しないため、attacking も同じ扱い。
  Python が正系。
- 効果側は確立形のみ: untap {select: {ref: self}}（第614弾）、
  シールド→手札は move {select: {zone: shield, owner: opp,
  count: 1}, to: hand, reason: return}（dmex13-073 の登録先例）。
- T1551 カイザー型: dmx06-s01 と同形。races フィルタは積集合
  照合のため races: [ハンター] で [レッド・コマンド・ドラゴン,
  ハンター] に当たる。
踏み台: T1551 自身がハンター。攻撃役は T1551、防御側は
タップした T001。対照は相手の T001 がタップした T1551 を
攻撃して勝たせる（防御側の勝利＝attacking: false）。
チャージとメインは常に pass。シールド選択は先頭を選ぶ。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1551 = ("自分のハンターが攻撃してバトルに勝った時、このクリーチャーを"
             "アンタップし、相手のシールドをひとつ選ぶ。相手はそのシールドを"
             "自身の手札に加える。\n"
             "W・ブレイカー(このクリーチャーはシールドを２枚ブレイクする)")

FORM_1551 = {
    "id": "T1551", "name": "T1551 カイザー型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 6, "power": 7000,
    "races": ["レッド・コマンド・ドラゴン", "ハンター"],
    "mana": 1, "text": TEXT_1551,
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "battle_win",
                  "subject": {"owner": "you",
                              "filter": {"races": ["ハンター"]}},
                  "attacking": True},
         "effect": [
             {"op": "untap", "select": {"ref": "self"}},
             {"op": "move",
              "select": {"zone": "shield", "owner": "opp",
                         "count": 1},
              "to": "hand", "reason": "return"}]},
    ],
    "keywords": ["double_breaker"],
}

KAISER = "T1551"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot626_parse_and_skeleton():
    d = find(PROTO, "T1551")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1551
    parse_card(d, TABLES)


def test_pilot626_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_1551)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot626_invalid_forms():
    bad = dict(FORM_1551)
    bad = {**FORM_1551,
           "abilities": [{**FORM_1551["abilities"][0],
                          "when": {**FORM_1551["abilities"][0]["when"],
                                   "attacking": "yes"}}]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _drive(e, attack_plan=(), stop=None, limit=400, on_decision=None):
    """attack_plan は (player, attacker_defn, target_defn) の列。
    チャージとメインは常に pass。シールド選択は先頭を選ぶ。
    on_decision(e, d) があれば決定ごとに呼ぶ（状態の仕込み用）。
    攻撃対象になるのはタップしたクリーチャーだけのため、相手ターンに
    攻撃される側はそのターンの charge 決定でタップしておくこと
    （この流れでは main 決定が出ない）。
    state["choose_cards"] はシールド選択などの出現回数。"""
    state = {"attacked": 0, "choose_cards": 0}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if on_decision:
            on_decision(e, d)
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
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
        elif kind == "choose_cards":
            state["choose_cards"] += 1
            e.answer([0])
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


def test_pilot626_attacking_win_fires(rules):
    """攻撃してバトルに勝つと誘発する: アンタップされ、相手の
    シールドが1枚手札へ移る。"""
    e = setup(rules, {"bz": [KAISER], "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 0, KAISER)].entered_turn = -1
    e.s.cards[_bz_cid(e, 1, "T001")].tapped = True
    st = _drive(e, attack_plan=((0, KAISER, "T001"),),
                stop=lambda e: _in_zone(e, "hand", 1, "T001")
                and len(e.zlist("shield", 1)) == 4)
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 1, "T001")  # 敗者は破壊される
    assert not e.s.cards[_bz_cid(e, 0, KAISER)].tapped  # アンタップ済み
    assert len(e.zlist("shield", 1)) == 4
    assert len(e.zlist("hand", 1)) == 1


def test_pilot626_defending_win_no_fire(rules):
    """対照: 防御側としてバトルに勝っても誘発しない。相手の
    T001 がタップした T1551 を攻撃して負ける（T1551 が勝つ）。
    シールド選択が出ず、相手のシールドは5枚・手札0枚のまま。
    （T1551 のタップ状態は停止時点でターン3開始のアンタップが
    済んでいるため照合しない。誘発の有無はシールド移動で見る）"""
    e = setup(rules, {"bz": [KAISER], "shield": ["T001"] * 5},
              {"bz": ["T001"], "shield": ["T001"] * 5},
              filler="T001")
    e.s.cards[_bz_cid(e, 1, "T001")].entered_turn = -1

    def _tap_kaiser(e, d):
        # ターン2の相手 charge 決定で T1551 をタップする（攻撃決定の
        # 生成より前でないと対象に出ない。ターン開始のアンタップで
        # 事前のタップは解けてしまうためここで仕込む）。
        if e.s.turn == 2 and d["kind"] == "charge" and d.get("player") == 1:
            e.s.cards[_bz_cid(e, 0, KAISER)].tapped = True

    st = _drive(e, attack_plan=((1, "T001", KAISER),),
                stop=lambda e: _in_zone(e, "graveyard", 1, "T001"),
                on_decision=_tap_kaiser)
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 1, "T001")  # 攻撃した T001 が負けて破壊
    assert st["choose_cards"] == 0  # シールド選択が出ない＝誘発しない
    assert len(e.zlist("shield", 1)) == 5
    # 手札1枚はターン2開始のドロー分のみ（シールドからの追加なし）
    assert len(e.zlist("hand", 1)) == 1
