# -*- coding: utf-8 -*-
"""第889弾: opponent_splits_piles（相手が束に分ける）— ドリフト（新規語彙なし）。

選定（rejects 634件を再センサス。統合後の新 main 6178ce05 基点）:
- 大半は範囲外: gr_summon 150、aura 109、hyperdimensional_zone 106(+7)、
  dragheart 45、hyperdimensional_summon 42、psychic_filter 27、out_of_game 23、
  duelist_link 20、outside_game 12、pandora_shift 4。
- victory_icon_filter / climax_dorongo は rejects から消滅（並行トラックで解消済み）。
- copy_abilities (2) / wd_field (1) / negate 系は見送り継続。
- master_j_tornado (2): GR召喚3回を含むため登録には gr_summon が要る＝範囲外で見送り。
- rarity_filter (2) / illustrator_filter (1): rarity / illustrator は
  converted に無く、実行時カードに載せるにはデータ模型の追加が要るため見送り。
- copy_creature (2) + copy_become (1): 「選んだクリーチャーになる」は特性コピー
  の新機構で、最小語彙ではないため見送り。
- king_cell (2): 新カードタイプ＋合体召喚で見送り。
- trigger_negation (1): 誘発の打ち消しは待機順序（101.4。ターン側の誘発が先に
  解決する）上、後から解決する打ち消し誘発では間に合わず、収集時諮問の新設が
  要るため本弾では見送り。
- attack_target_choice (1): 過去の評価どおり、攻撃宣言の対象選択を相手側へ
  移すエンジン手術で重いため見送り。
- execute_replacement_to_mana (1+多重1): cast イベントは _record_for が
  レコードを作らず置換が諮問されない上、h_play では呪文解決が cast イベント
  とは別タスクのため置換だけでは解決を止められない。2箇所の新設が要るため見送り。
- soul_evolution (1) / look_replacement (1) / shield_deck_swap (1) /
  choose_two_players (1) / ore_evolution (1) / venue_reference (2) /
  mugon_gate_period (1) / enters_replacement (1): それぞれ新機構・新概念・
  多人数・物理・データ欠落・範囲外で見送り。
- opponent_splits_piles (1): dm22ex1-079「ドンドン選べナウ」は単一条項の呪文で、
  既存形のみで表せる。山札上5枚の公開は choose {from_top, look, count: all}
  ＋ as: pile（dm22-045 / dm20-s02 の確立形）、相手の分割は choose
  {ref: pile, chooser: opp, count: any}（第508弾の chooser: opp＋count: any）、
  束の選択は modal（474件の使用実績）、残りは ref: pile の move（移動済み
  カードの参照は gen が進んで stale になり自動で外れる＝dm20-s02 形）。

結論（ドリフト。既存語彙のみ）:
- defs/schema/エンジン/Rust の変更なし。
- proto T1898（FORM_889）。次の番号: パイロット890 / プロト T1899。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent

TEXT_1898 = ("自分の山札の上から５枚を表向きにする。相手はその５枚を２つの束に分ける。"
             "自分は一方の束を手札に加え、もう一方を墓地に置く。（第889弾）")

FORM_1898 = {
    "id": "T1898", "name": "試験・ドンドン選べナウ型",
    "types": ["spell"], "civs": ["water"],
    "cost": 4, "mana": 1,
    "text": TEXT_1898,
    "spell": [
        {"op": "choose",
         "select": {"zone": "deck", "owner": "you", "from_top": 5,
                    "look": True, "count": "all"},
         "as": "pile", "reveal": True},
        {"op": "choose",
         "select": {"ref": "pile", "chooser": "opp", "look": True,
                    "count": "any"},
         "as": "pile_a"},
        {"op": "modal", "modes": [
            [{"op": "move", "select": {"ref": "pile_a", "count": "all"},
              "to": "hand", "reason": "return"},
             {"op": "move", "select": {"ref": "pile", "count": "all"},
              "to": "graveyard", "reason": "put"}],
            [{"op": "move", "select": {"ref": "pile_a", "count": "all"},
              "to": "graveyard", "reason": "put"},
             {"op": "move", "select": {"ref": "pile", "count": "all"},
              "to": "hand", "reason": "return"}],
         ]},
    ],
}

# 山札上の5枚の目印（互いに異なる defn）。T009 は水マナ役も兼ねる。
MARKERS = ("T004", "T005", "T008", "T009", "T030")


def _cid(e, zone, p, defn):
    return next(c for c in e.zlist(zone, p) if e.cdef(c).id == defn)


def _top5(e):
    """山札の上5枚を MARKERS の順に並べ替える。"""
    deck = e.s.zones["deck"][0]
    top = [next(c for c in deck if e.s.cards[c].defn == d) for d in MARKERS]
    rest = [c for c in deck if c not in top]
    e.s.zones["deck"][0] = top + rest
    return top


def _to_main(e):
    """p0 の main 決定まで進め、その Decision と option keys を返す。charge は pass。"""
    for _ in range(300):
        d = e.advance()
        assert d is not None, "game ended before main"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 0:
            return d, keys
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("no main decision")


def _cast_and_split(e, opp_pick, mode):
    """T1898 を唱え、相手が opp_pick（defn の集合）を pile_a に分け、
    自分が mode（0: pile_a→手札 / 1: pile_a→墓地）を選ぶ。
    modal 回答の次の advance() で移動タスクが走り切るので、その決定は
    答えずに返す（両者とも手札にやることが無い局面では main 決定が
    自動 pass されて charge 決定だけが続くため、main 待ちはしない）。"""
    _, keys = _to_main(e)
    assert "play:T1898" in keys
    e.answer([keys.index("play:T1898")])
    done_split = False
    done_mode = False
    for _ in range(400):
        d = e.advance()
        assert d is not None, "game ended before split finished"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "choose_cards" and d["player"] == 1 and not done_split:
            assert len(d["options"]) == 5
            idx = [i for i, o in enumerate(d["options"])
                   if e.s.cards[o["cid"]].defn in opp_pick]
            assert len(idx) == len(opp_pick), (
                f"opponent options {[e.s.cards[o['cid']].defn for o in d['options']]}, want {opp_pick}")
            e.answer(idx)
            done_split = True
        elif d["kind"] == "choose_mode" and d["player"] == 0 and not done_mode:
            assert len(d["options"]) == 2
            e.answer([mode])
            done_mode = True
        elif done_split and done_mode:
            # modal 回答後の advance() で移動が完了している
            return
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("split drive limit reached")


def _setup(rules, e_seed=889):
    e = setup(rules, {"hand": ["T1898"], "mana": ["T009"] * 4,
               "deck": list(MARKERS)},
              {"shield": ["T001"]}, seed=e_seed)
    _top5(e)
    return e


def _zone_defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


# ---------- 形 ----------

def test_pilot889_proto_form():
    assert {k: v for k, v in find(PROTO, "T1898").items()
            if k != "source"} == FORM_1898


def test_pilot889_parse():
    assert parse_card(copy.deepcopy(FORM_1898), TABLES) is not None


def test_pilot889_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1898)))
    assert not errs, [str(e)[:200] for e in errs]


# ---------- 実挙動 ----------

def test_pilot889_split_two_three_mode0(rules):
    """相手が2枚を pile_a に分け、自分が mode 0（pile_a→手札）を選ぶ。
    pile_a 2枚が手札、残り3枚が墓地。山札の残りは動かない。"""
    e = _setup(rules)
    _cast_and_split(e, {"T004", "T005"}, 0)
    assert _zone_defns(e, "hand", 0) == ["T004", "T005"]
    assert _zone_defns(e, "graveyard", 0) == ["T008", "T009", "T030", "T1898"]
    # 5枚の目印はすべて山札を離れている
    assert not any(e.s.cards[c].defn in MARKERS
                   for c in e.s.zones["deck"][0])


def test_pilot889_split_two_three_mode1(rules):
    """同じ分割で mode 1（pile_a→墓地）を選ぶと、束の行き先が入れ替わる。"""
    e = _setup(rules, 890)
    _cast_and_split(e, {"T004", "T005"}, 1)
    assert _zone_defns(e, "hand", 0) == ["T008", "T009", "T030"]
    assert _zone_defns(e, "graveyard", 0) == ["T004", "T005", "T1898"]


def test_pilot889_split_none_mode0(rules):
    """相手が0枚を選ぶ（pile_a は空）と、mode 0 では5枚すべて墓地へ。"""
    e = _setup(rules, 891)
    _cast_and_split(e, set(), 0)
    assert _zone_defns(e, "hand", 0) == []
    assert _zone_defns(e, "graveyard", 0) == ["T004", "T005", "T008", "T009", "T030", "T1898"]


def test_pilot889_split_all_mode0(rules):
    """相手が5枚すべてを選ぶと、mode 0 では5枚すべて手札へ。"""
    e = _setup(rules, 892)
    _cast_and_split(e, set(MARKERS), 0)
    assert _zone_defns(e, "hand", 0) == sorted(MARKERS)
    assert _zone_defns(e, "graveyard", 0) == ["T1898"]
