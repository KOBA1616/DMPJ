"""語彙パイロット第630弾: battle_win_opponent_filter
（《無法秘伝 悪・即・斬》の呪文効果「選んだクリーチャーが
ゴッド相手のバトルに勝った時アンタップ」「ゴッド以外相手の
バトルにこのターンはじめて勝った時アンタップ」、pure 1件）。

新規語彙なし。既存部品の組み合わせで完結する。
- バトル勝利の相手絞りは when {event: battle_win,
  opponent: {filter: {race_has: ゴッド}}}（battle_win
  レコードは opponent を持つ。第626弾で attacking フラグが
  入ったのと同じ _match_when の opponent 照合。battle_start
  の opponent フィルタと同型）。
- ゴッドは種族（races: [ゴッド]、race_has: ゴッドで照合。
  タイプ god は存在しない）。
- 選んだクリーチャーへの遅延は delayed_trigger（duration
  既定 end_of_turn、once: false。dmrp04m-017 / promoy14-074
  の登録先例と同型）。when の subject: {ref: chosen} は
  生成時に refs へ解決される（op_delayed_trigger）。
- 「このターンはじめて」は effect 内の op: if＋
  self_marked／mark {of_self: true}（呪文インスタンス毎の
  印。第216弾の mark-scope 基盤）。
- T1555 悪即斬型: dmr09-101 の呪文効果と同形（アタック・
  チャンスの declare は partial 構築済みのため本弾の対象外）。
踏み台: T142（13000）は T053（ゴッド・2000）、T001・T002
（非ゴッド・2000／1000）に全勝する。相手3体はタップ済み
で置く。呪文は火4マナ（T143×4）で唱える。
"""
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()

TEXT_1555 = ("バトルゾーンにある自分のクリーチャーを１体選ぶ。"
             "このターン、そのクリーチャーがゴッド相手のバトルに"
             "勝った時、そのクリーチャーをアンタップする。その"
             "クリーチャーがゴッド以外のクリーチャー相手のバトルに"
             "このターンはじめて勝った時、そのクリーチャーを"
             "アンタップする。")

FORM_1555 = {
    "id": "T1555", "name": "T1555 悪即斬型",
    "types": ["spell"], "civs": ["fire"],
    "cost": 4, "mana": 1, "text": TEXT_1555,
    "spell": [
        {"op": "choose",
         "select": {"zone": "bz", "owner": "you",
                    "filter": {"types": ["creature"]}, "count": 1},
         "as": "chosen"},
        {"op": "delayed_trigger",
         "when": {"event": "battle_win", "subject": {"ref": "chosen"},
                  "opponent": {"filter": {"race_has": "ゴッド"}}},
         "effect": [{"op": "untap", "select": {"ref": "chosen"}}],
         "once": False},
        {"op": "delayed_trigger",
         "when": {"event": "battle_win", "subject": {"ref": "chosen"},
                  "opponent": {"filter": {"not_race_has": "ゴッド"}}},
         "effect": [{"op": "if",
                     "cond": {"not": {"self_marked": "aku_soku_zan_first"}},
                     "then": [{"op": "mark", "name": "aku_soku_zan_first",
                               "of_self": True},
                              {"op": "untap", "select": {"ref": "chosen"}}]}],
         "once": False},
    ],
}

CHOSEN = "T142"
GOD = "T053"


@pytest.fixture(scope="module")
def rules():
    return full_rules()


def test_pilot630_parse_and_skeleton():
    d = find(PROTO, "T1555")
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1555
    parse_card(d, TABLES)


def test_pilot630_form_matches_json_schema():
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
    errs = list(v.iter_errors(copy.deepcopy(FORM_1555)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot630_invalid_forms():
    bad = {**FORM_1555,
           "spell": [{**FORM_1555["spell"][1], "once": "yes"}]}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


def _bz_cid(e, p, defn):
    return next(c for c in e.bz_tops(p)
                if e.s.cards[c].defn == defn)


def _in_zone(e, zone, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist(zone, player))


def _drive(e, attack_plan=(), stop=None, cast=True, limit=400):
    """charge は pass、main で T1555 を唱える（cast が真の時のみ）。
    pay_mana は先頭、choose_cards は T142 を選ぶ。攻撃は
    attack_plan の順に T142 で行う。"""
    state = {"attacked": 0, "cast": False, "choose_cards": 0,
             "untapped_before": []}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "charge":
            e.answer([keys.index("pass")])
        elif kind == "main":
            play = next((k for k in keys if k.startswith("play:T1555")),
                        None)
            if cast and play is not None and not state["cast"]:
                state["cast"] = True
                e.answer([keys.index(play)])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer([0])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "choose_cards":
            state["choose_cards"] += 1
            want = next((i for i, k in enumerate(keys)
                         if "T142" in k), 0)
            e.answer([want])
        elif kind == "attack" and state["attacked"] < len(attack_plan):
            p, atk, tgt = attack_plan[state["attacked"]]
            if d.get("player") == p:
                want = f"attack:{atk}:{tgt}"
                if want in keys:
                    cid = _bz_cid(e, 0, CHOSEN)
                    state["untapped_before"].append(
                        not e.s.cards[cid].tapped)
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
        elif kind == "yes_no":
            e.answer([keys.index("yes")])
        elif kind == "choose_shields":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            break
    return state


def _setup(e_rules):
    e = setup(e_rules,
              {"hand": ["T1555"], "mana": ["T143"] * 4,
               "bz": [CHOSEN], "shield": ["T001"] * 5},
              {"bz": [GOD, "T001", "T002"], "shield": ["T001"] * 5},
              filler="T001")
    for defn in (GOD, "T001", "T002"):
        e.s.cards[_bz_cid(e, 1, defn)].tapped = True
    return e


def test_pilot630_god_win_untaps_first_nongod_untaps_once(rules):
    """ゴッドに勝つとアンタップ（何度でも）、非ゴッドに初めて
    勝つとアンタップ、2度目はアンタップしない。"""
    e = _setup(rules)
    st = _drive(e, attack_plan=((0, CHOSEN, GOD),
                                (0, CHOSEN, "T001"),
                                (0, CHOSEN, "T002")),
                stop=lambda e: _in_zone(e, "graveyard", 1, GOD)
                and _in_zone(e, "graveyard", 1, "T001")
                and _in_zone(e, "graveyard", 1, "T002")
                and e.s.cards[_bz_cid(e, 0, CHOSEN)].tapped)
    assert st["cast"]
    assert st["attacked"] == 3
    # 攻撃2回目・3回目の直前に選んだクリーチャーはアンタップ
    # 済み（＝ゴッド勝利と非ゴッド初勝利のアンタップが発火）
    assert st["untapped_before"] == [True, True, True]
    assert _in_zone(e, "graveyard", 1, GOD)
    assert _in_zone(e, "graveyard", 1, "T001")
    assert _in_zone(e, "graveyard", 1, "T002")
    # 3回目のバトル（非ゴッド2度目）の後はアンタップしない。
    # 停止は3回目の解決直後の決定（自分のターン2の開始より前）
    # なので、ここでタップのままなら印が効いている。
    assert e.s.cards[_bz_cid(e, 0, CHOSEN)].tapped


def test_pilot630_no_spell_no_untap(rules):
    """対照: 呪文を唱えなければバトルに勝ってもアンタップしない。"""
    e = _setup(rules)
    st = _drive(e, attack_plan=((0, CHOSEN, GOD),),
                stop=lambda e: _in_zone(e, "graveyard", 1, GOD),
                cast=False)
    assert not st["cast"]
    assert st["attacked"] == 1
    assert _in_zone(e, "graveyard", 1, GOD)
    assert e.s.cards[_bz_cid(e, 0, CHOSEN)].tapped
