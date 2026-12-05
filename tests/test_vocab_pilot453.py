"""語彙パイロット第453弾: 「このクリーチャーが出た時、
次の相手のターン、相手はクリーチャーを1体しか
出せない」（opponent_creature_entry_limit_once_per_turn、
pure 2件）。

センサス（rejects 1,875件を取り直し）: pure 1,727件
（970家族）/ multi 130件 / 空 gaps 18件。在範囲の
pure 家族はすべて4件以下のロングテール。第450・451弾で
個別評価して見送った候補（cost_sum_of_revealed /
spell_replay / shield_manipulation / dokindam_gacha /
victory_icon_filter / climax_dorongo / doron_go /
cancel_attack / next_spell_cost_reduction / flying /
dynamic_name_reference_filter / conditional_resummon）
は覆す根拠が無く再提案しない。残置群（dm27-051 の
発生源紐づけ、dmr09-v01 の複合）も避けた。

選定根拠: 本ファミリーは第452弾で「本弾の _enter_limit
を土台に保留形（action_limit〔第254弾〕の対）を足す
別弾の候補」として明示的に記録された将来候補である。
対象2件は同名カード（キャンベロ）の別刷で同型
（CIP 誘発で次の相手のターンだけ出場を1体に制限）、
partial は骨格完備で未解決は本 gap 1件だけ。

新規語彙は最小の1つ: 効果 op **enter_limit**
{player, count, until}（第452弾の常在型キー
enter_limit {count} と同名の保留形。第254弾
action_limit の対）。保留は新設の状態
s.enter_limits（{player, count, caster, created,
applies_turn, until}。Rust state.rs / setup.rs に
ミラー追加）に積み、読み取りと執行は第452弾の
_enter_limit / _play_options を共用する（常在型と
保留の最小値を取る。執行範囲も同じ: 効果による
出場は止めず、出た分は entered:{p} で数える）。
期限は st_start で落とす（第254弾の作法）。

効くターン（applies_turn）の固定: 文面は「次の
相手のターン」。解決したのが制限される側自身の
ターン中なら、そのターンは「次の」ではないので、
applies_turn = created + 2（それ以外は created + 1）
とし、読み取りは s.turn == applies_turn の時だけ
効かせる。第254弾の素朴な移植（created + 1 で失効）
では、相手ターン中に出た場合にそのターンの残りへ
効いてしまい次の相手のターンには失効する誤りに
なるため、判別テストで固定した。

対象（2件とも同名カードの別刷。identity 実測で
canon は dm25ex2-006、dm22bd2-008 はその alias）:
- dm25ex2-006 キャンベロ <レッゾ.Star>（canon）。
  partial は abilities 2件構築済み（侵略 declare／
  離脱時アンタップ trigger）で、**補完あり:
  abilities のみ**（CIP trigger 1件を文面の条項順に
  declare の直後へ挿入。text・keywords は公式全文・
  完備）。alias は identity で9件（dm22bd2-008 /
  dm22ex1-010 / dm22ex1-chog04 / dm22rp2-sp3 /
  dm22rp2x-sp3 / dmrp19-a07 / dmrp19-b07 /
  dmrp19-s05 / promoy20-074）。
- dm22bd2-008 キャンベロ ＜レッゾ.Star＞（旧刷。
  文面は句読点・助詞だけが違う）。canon の alias
  でありながら rejects に独自行を持つ。
  load_rows の canonical_rows で旧刷は変換対象から
  外れるため、ラウンドでは canon のみを提出し、
  本行は alias 畳み込みとして処理する（申し送り参照）。

形: trigger {when: {event: move, to: bz,
subject: self}, effect: [{op: enter_limit,
player: opp, count: 1, until: opp_next_turn}]}。

エンジン変更: dmsim/base/opvocab.py（OP_ARGS に
enter_limit を追加）、dmsim/engine/ops.py
（op_enter_limit の新設）、dmsim/engine/state.py
（enter_limits フィールドの新設）＋ Rust ミラー
（rust/dmcore/src/state.rs / setup.rs）、
dmsim/engine/turn.py（_enter_limit が保留も読む＋
st_start で期限を落とす）、dmsim/engine/
bundle_canon.py（_NO_MOVE_OPS に追加）、
data/schema/card.schema.json を再生成（差分は
enter_limit の op 変種のみ）。rust_stamp は
第445弾起因で stale のまま据え置き（Python のみ
動作。本弾の変更でも再記録しない）。

proto: T1256（dm25ex2-006 型）。判別役: T1257
（保留形 count: 2）/ T1258（保留形 count: 0）/
T001（コスト2素体クリーチャー。召喚役とマナ役）/
T1252（自然コスト7呪文。制限下でも呪文は出せる
判別）。

実挙動の注入は第450弾の ev_task 作法（対象の
main 判断の直後に手札からバトルゾーンへ move を
積む）。P1 に main 判断を発生させるため、P1 は
マナと素体クリーチャーを持つ。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が
復活するので scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

NAME = "キャンベロ <レッゾ.Star>"
TEXT = ("スター進化：レクスターズまたは火の、クリーチャー１体の上に置く。\n"
        "侵略：火のコスト４以上のレクスターズ（自分の火のコスト４以上の"
        "レクスターズが攻撃する時、自分の手札にあるこのクリーチャーを"
        "その上に置いてもよい）\n"
        "W・ブレイカー\n"
        "このクリーチャーが出た時、次の相手のターン中、相手は"
        "クリーチャーを１体までしか出せない。\n"
        "このクリーチャーが離れた時、その下にあったクリーチャーを"
        "アンタップする。")
DECLARE = {"kind": "declare", "zone": "hand",
           "when": {"event": "attack",
                    "subject": {"owner": "you",
                                "filter": {"civs": ["fire"], "cost_ge": 4,
                                           "race_has": "レクスターズ"}}},
           "effect": [{"op": "may",
                       "body": [{"op": "invade",
                                 "onto": {"ref": "event.subject"}}]}]}
CIP = {"kind": "trigger",
       "when": {"event": "move", "to": "bz", "subject": "self"},
       "effect": [{"op": "enter_limit", "player": "opp", "count": 1,
                   "until": "opp_next_turn"}]}
LEAVE = {"kind": "trigger",
         "when": {"event": "move", "from": "bz", "subject": "self"},
         "effect": [{"op": "untap", "select": {"ref": "event.under"}}]}
FORM = {"id": "dm25ex2-006", "name": NAME,
        "types": ["creature", "evolution"], "civs": ["fire"],
        "cost": 5, "power": 7000,
        "races": ["ジョーカーズ", "ソニック・コマンド", "レクスターズ"],
        "mana": 1, "star": True,
        "evolve_from": {"any_of": [{"race_has": "レクスターズ"},
                                   {"civs": ["fire"]}]},
        "text": TEXT, "keywords": ["double_breaker"],
        "abilities": [DECLARE, CIP, LEAVE]}

NAME_OLD = "キャンベロ ＜レッゾ.Star＞"
TEXT_OLD = ("スター進化：レクスターズまたは火のクリーチャー１体の上に置く。\n"
            "侵略：火のコスト４以上のレクスターズ（自分の火のコスト４以上の"
            "レクスターズが攻撃する時、自分の手札にあるこのクリーチャーを"
            "その上に重ねてもよい）\n"
            "W・ブレイカー\n"
            "このクリーチャーが出た時、次の相手のターン、相手は"
            "クリーチャーを１体しか出せない。\n"
            "このカードが離れた時、その下にあったクリーチャーを"
            "アンタップする。")
FORM_OLD = {**FORM, "id": "dm22bd2-008", "name": NAME_OLD,
            "text": TEXT_OLD}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T002", "seed": 1,
                                  "deck_size": 20})


def _run(rules, defn, inject_turn, inject_player, stop_turn,
         p0_extra=None):
    """inject_player の inject_turn の main 判断の直後に、
    P1 の手札の defn をバトルゾーンへ注入する（第450弾の
    ev_task 作法）。P0 の main では T001 を可能な限り
    召喚し、ターンごとの召喚数と、注入直後の保留、
    各ターン main での play 選択肢を記録して返す。"""
    p0 = {"hand": ["T001"] * 3 + (p0_extra or []),
          "mana": ["T001"] * 9, "deck": ["T001"] * 15}
    p1 = {"hand": [defn, "T001"], "mana": ["T001"] * 5,
          "deck": ["T001"] * 15}
    e = _build(rules, p0, p1)
    src = next(c for c in e.zlist("hand", 1)
               if e.s.cards[c].defn == defn)
    state = {"injected": False, "pending": None, "summons": {},
             "offers": {}}
    for _ in range(3000):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if not state["injected"] and d["kind"] == "main" \
                and d.get("player") == inject_player \
                and e.s.turn == inject_turn:
            e._push(e.ev_task([{"ev": "move",
                                "subject": e.s.ref(src),
                                "to": "bz", "reason": "summon"}]))
            state["injected"] = True
            continue
        if state["injected"] and state["pending"] is None \
                and e.s.enter_limits:
            state["pending"] = copy.deepcopy(e.s.enter_limits)
        if d["kind"] == "main" and d.get("player") == 0 \
                and e.s.turn >= 3:
            state["offers"].setdefault(e.s.turn, []).append(
                [k for k in keys if k.startswith("play:")])
            hit = [i for i, k in enumerate(keys)
                   if k.startswith("play:T001")]
            if hit:
                state["summons"][e.s.turn] = \
                    state["summons"].get(e.s.turn, 0) + 1
                e.answer([hit[0]])
                continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if e.s.turn > stop_turn:
            break
    assert state["injected"]
    return e, state


# ---------- parse / validation ----------

def test_pilot453_proto_parse(rules):
    c = proto_card("T1256")
    for k in ("name", "types", "civs", "cost", "power", "races",
              "mana", "star", "evolve_from", "text", "keywords",
              "abilities"):
        assert c[k] == FORM[k], k
    d = rules.cards["T1256"]
    assert CIP in d.abilities
    parse_card(proto_card("T1257"), TABLES)
    parse_card(proto_card("T1258"), TABLES)


def test_pilot453_form_raw_parse():
    for form in (FORM, FORM_OLD):
        d = parse_card(copy.deepcopy(form), TABLES)
        assert CIP in d.abilities
        assert DECLARE in d.abilities
        assert LEAVE in d.abilities


def test_pilot453_def_errors():
    def bad_op(**kw):
        form = copy.deepcopy(FORM)
        op = {"op": "enter_limit", "player": "opp", "count": 1,
              "until": "opp_next_turn"}
        op.update(kw)
        form["abilities"][1]["effect"] = [op]
        return form

    bad_count_type = bad_op(count="1")
    bad_no_until = copy.deepcopy(FORM)
    bad_no_until["abilities"][1]["effect"] = [
        {"op": "enter_limit", "player": "opp", "count": 1}]
    bad_extra_key = bad_op(zone="bz")
    bad_op_name = copy.deepcopy(FORM)
    bad_op_name["abilities"][1]["effect"] = [
        {"op": "enter_lmit", "player": "opp", "count": 1,
         "until": "opp_next_turn"}]
    for bad in (bad_count_type, bad_no_until, bad_extra_key,
                bad_op_name):
        with pytest.raises(DefError):
            parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_limit_next_opponent_turn(rules):
    """本ケース: 自分のターン（ターン2）に出た時、次の
    相手のターン（ターン3）は1体しか出せず、ターン5には
    回復する。保留は applies_turn = 3 で固定される。"""
    e, st = _run(rules, "T1256", inject_turn=2, inject_player=1,
                 stop_turn=5)
    assert st["pending"] == [{"player": 0, "count": 1, "caster": 1,
                              "created": 2, "applies_turn": 3,
                              "until": "opp_next_turn"}]
    assert st["summons"].get(3, 0) == 1
    assert st["summons"].get(5, 0) >= 2
    assert e.s.enter_limits == []  # 期限で落ちている


def test_created_during_opponent_turn_applies_next(rules):
    """判別: 相手のターン中（ターン3）に出た場合は、その
    ターンの残りには効かず、次の相手のターン（ターン5）
    に効く（素朴な第254弾移植との判別）。"""
    e, st = _run(rules, "T1256", inject_turn=3, inject_player=0,
                 stop_turn=5)
    assert st["pending"] == [{"player": 0, "count": 1, "caster": 1,
                              "created": 3, "applies_turn": 5,
                              "until": "opp_next_turn"}]
    assert st["summons"].get(3, 0) >= 2  # 出たターンには効かない
    assert st["summons"].get(5, 0) == 1  # 次の相手のターンに効く


def test_pending_count_two(rules):
    """判別役 T1257（count: 2）: 次の相手のターンは
    2体まで出せる。"""
    e, st = _run(rules, "T1257", inject_turn=2, inject_player=1,
                 stop_turn=3)
    assert st["pending"][0]["count"] == 2
    assert st["pending"][0]["applies_turn"] == 3
    assert st["summons"].get(3, 0) == 2


def test_pending_count_zero_spells_still_offered(rules):
    """判別役 T1258（count: 0）: 次の相手のターンは
    クリーチャーを1体も出せないが、呪文は提示される。"""
    e, st = _run(rules, "T1258", inject_turn=2, inject_player=1,
                 stop_turn=3, p0_extra=["T1252"])
    assert st["pending"][0]["count"] == 0
    assert st["summons"].get(3, 0) == 0
    turn3 = st["offers"].get(3, [])
    assert turn3 and all("play:T001" not in play for play in turn3)
    assert any("play:T1252" in play for play in turn3)


def test_no_pending_no_limit(rules):
    """対照: 保留が無ければ同じターンに3体出せる。"""
    e = _build(rules,
               {"hand": ["T001"] * 3, "mana": ["T001"] * 8,
                "deck": ["T001"] * 15},
               {"hand": ["T001"], "mana": ["T001"] * 5,
                "deck": ["T001"] * 15})
    summons = 0
    for _ in range(600):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d.get("player") == 0 \
                and e.s.turn == 1:
            hit = [i for i, k in enumerate(keys)
                   if k.startswith("play:T001")]
            if hit:
                summons += 1
                e.answer([hit[0]])
                continue
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if e.s.turn > 1:
            break
    assert summons == 3
    assert e.s.enter_limits == []
