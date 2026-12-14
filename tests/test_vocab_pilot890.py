# -*- coding: utf-8 -*-
"""第890弾: choose_two_players（プレイヤーを２人選ぶ）— ドリフト（新規語彙なし）。

選定（rejects 633件を再センサス。統合後の新 main 6178ce05 基点）:
- 大半は範囲外: gr_summon 150、aura 109、hyperdimensional_zone 106(+7)、
  dragheart 45、hyperdimensional_summon 42、psychic_filter 27、out_of_game 23、
  duelist_link 20、outside_game 12、pandora_shift 4、reversal_strike_hyperdimensional
  2(+1)、dragheart_equip 2、hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、
  psychic_chance 1、dragheart_from_hyperspatial 1、aura_filter 1、
  outside_game_pack 1、outside_game_music 1。
- victory_icon_filter / climax_dorongo は rejects から消滅済み（並行トラックで解消）。
- copy_abilities (2): 非均一（期間つき付与と常在型の取得）で見送り継続。
- master_j_tornado (2): GR召喚3回を含むため範囲外で見送り。
- rarity_filter (2) / illustrator_filter (1): rarity / illustrator は
  converted に無く、実行時カードに載せるにはデータ模型の追加が要るため見送り。
- copy_creature (2) + copy_become (1): 「選んだクリーチャーになる」は特性コピー
  の新機構で、最小語彙ではないため見送り。
- king_cell (2): 新カードタイプ＋合体召喚で見送り。
- venue_reference (2): partial null・text 空でデータ欠落のため見送り。
- ignore_spell_effects (2, 多重): partial null＋ムゲンクライム未実装で見送り。
- ore_evolution (1): 物理ギミックで再現不可のため見送り。
- attack_target_choice (1): 過去の評価どおり、攻撃宣言の対象選択を相手側へ
  移すエンジン手術で重いため見送り。
- wd_field (1): 非均一で見送り継続。
- look_replacement (1): 見るイベント自体がエンジンに無く見送り。
- multicolor_mana_buso (1): ドラグハート条項を含むため範囲外で見送り。
- soul_evolution (1): ソウル共有の進化照合は別機構のため見送り。
- mugon_gate_period (1): 代替コスト＋多ゾーン参照で重いため見送り。
- trigger_negation (1): 誘発の打ち消しは収集時諮問の新設が要るため見送り。
- shield_deck_swap (1): ゾーン交換の新 op が要るため見送り。
- enters_replacement (1) / master_gods (1): 超次元・GR条項を含むため範囲外。
- choose_two_players (1) を選択。dm23bd7-008「偽衒学者の交渉」。
  第889弾は「多人数」として見送ったが再測定で覆る。2人対戦のエンジンでは
  「プレイヤーを２人選ぶ」は両プレイヤー以外に選びようがなく、選択は強制で
  近似ではない（各プレイヤー条項の確立形 dmex13-s08 / dmbd19-006 の
  draw {player: each}、dm23ex2-080 の you/opp 分割と同型）。
  プレイヤー単位の反復効果も既存形で表せる。「３枚まで引く」は repeat 3＋
  may＋draw 1（dm21-040 等の確立形）で、may は player 指定可（ops.py:368）、
  draw も player: opp 可（dm23ex2-080）。「シールド化」は move
  {zone: deck, from_top: 1} → shield, reason: charge（dm23bd5-037 の
  「シールド化する」と同文、dm24sd2-004 の owner: opp 版あり）。

結論（ドリフト。既存語彙のみ）:
- defs/schema/エンジン/Rust の変更なし。
- proto T1899（FORM_890）。次の番号: パイロット891 / プロト T1900。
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

TEXT_1899 = ("プレイヤーを２人選ぶ。それらのプレイヤーはカードを３枚まで引く。"
             "プレイヤーを２人選ぶ。それらのプレイヤーは自身の山札の上から１枚目を"
             "シールド化する。（第890弾）")

FORM_1899 = {
    "id": "T1899", "name": "試験・偽衒学者の交渉型",
    "types": ["spell"], "civs": ["light", "water"],
    "cost": 5, "mana": 1,
    "text": TEXT_1899,
    "spell": [
        {"op": "repeat", "times": 3, "body": [
            {"op": "may", "body": [{"op": "draw", "count": 1}]},
        ]},
        {"op": "repeat", "times": 3, "body": [
            {"op": "may", "player": "opp", "body": [
                {"op": "draw", "count": 1, "player": "opp"}]},
        ]},
        {"op": "move",
         "select": {"zone": "deck", "owner": "you", "from_top": 1},
         "to": "shield", "reason": "charge"},
        {"op": "move",
         "select": {"zone": "deck", "owner": "opp", "from_top": 1},
         "to": "shield", "reason": "charge"},
    ],
}


def _set_top(e, p, defns):
    """山札の上から defns の順に並べ替える（残りはそのまま）。"""
    deck = e.s.zones["deck"][p]
    top = []
    for d in defns:
        c = next(c for c in deck if e.s.cards[c].defn == d and c not in top)
        top.append(c)
    rest = [c for c in deck if c not in top]
    e.s.zones["deck"][p] = top + rest


def _setup(rules, e_seed=890):
    # マナは光1＋水4: 光/水の2色呪文は各文明のマナが1枚ずつ要るため、
    # 水だけでは _mana_choices が空になり唱えられない（第890弾の測定）。
    # 山札の上5枚は目印で固定する（相手の上5枚目は解決後のターン・ドロー用）。
    e = setup(rules, {"hand": ["T1899"], "mana": ["T009"] * 4 + ["T004"],
               "deck": ["T004", "T004", "T005", "T030"]},
              {"deck": ["T005", "T005", "T004", "T004", "T030"], "shield": ["T001"]},
              seed=e_seed)
    _set_top(e, 0, ["T004", "T005", "T030", "T004"])
    _set_top(e, 1, ["T005", "T004", "T030", "T005", "T004"])
    return e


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


def _cast(e, p0_answers, p1_answers):
    """T1899 を唱え、may 諮問に p0_answers / p1_answers（bool の列）で答える。
    呪文の解決後、相手ターンの charge 諮問まで進めて返す（その時点では相手の
    ターン・ドロー済み。解決直後に main 決定は出ない＝手札に唱えられるカードが
    無く main が自動 pass されるため、main 待ちではターンが回り切ってしまう）。"""
    _, keys = _to_main(e)
    assert "play:T1899" in keys
    e.answer([keys.index("play:T1899")])
    p0_i = p1_i = 0
    for _ in range(600):
        d = e.advance()
        assert d is not None, "game ended before spell resolved"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no" and d["player"] == 0 and p0_i < len(p0_answers):
            e.answer([keys.index("yes" if p0_answers[p0_i] else "no")])
            p0_i += 1
        elif d["kind"] == "yes_no" and d["player"] == 1 and p1_i < len(p1_answers):
            e.answer([keys.index("yes" if p1_answers[p1_i] else "no")])
            p1_i += 1
        elif (p0_i == len(p0_answers) and p1_i == len(p1_answers)
              and d["kind"] == "charge" and d["player"] == 1):
            return
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("drive limit reached")


def _zone_defns(e, zone, p):
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


# ---------- 形 ----------

def test_pilot890_proto_form():
    assert {k: v for k, v in find(PROTO, "T1899").items()
            if k != "source"} == FORM_1899


def test_pilot890_parse():
    assert parse_card(copy.deepcopy(FORM_1899), TABLES) is not None


def test_pilot890_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_1899)))
    assert not errs, [str(e)[:200] for e in errs]


# ---------- 実挙動 ----------

def test_pilot890_draw_all_and_shieldify(rules):
    """両者とも3枚ずつ引く。自分は T004/T005/T030 を引き T004 をシールド化、
    相手は T005/T004/T030 を引き T005 をシールド化。その後、相手ターンの
    ドローで相手は T004 をさらに引く（山札上5枚目を目印にしたため確定）。"""
    e = _setup(rules)
    _cast(e, [True, True, True], [True, True, True])
    assert _zone_defns(e, "hand", 0) == ["T004", "T005", "T030"]
    assert _zone_defns(e, "hand", 1) == ["T004", "T004", "T005", "T030"]
    assert _zone_defns(e, "shield", 0) == ["T001"] * 5 + ["T004"]
    assert _zone_defns(e, "shield", 1) == ["T001", "T005"]
    assert _zone_defns(e, "graveyard", 0) == ["T1899"]
    # 目印はすべて山札を離れている（自分の T004 は引いた1枚＋シールド化1枚、
    # 相手の T005 は引いた1枚＋シールド化1枚、T004 は引いた1枚＋ターンドロー1枚）
    assert "T004" not in _zone_defns(e, "deck", 0)
    assert "T005" not in _zone_defns(e, "deck", 0)
    assert "T030" not in _zone_defns(e, "deck", 0)
    assert "T004" not in _zone_defns(e, "deck", 1)
    assert "T005" not in _zone_defns(e, "deck", 1)
    assert "T030" not in _zone_defns(e, "deck", 1)


def test_pilot890_draw_partial(rules):
    """自分は yes/no/yes で T004・T005 の2枚だけ引き、T030 をシールド化。
    相手は3回とも no で0枚、T005 をシールド化。相手ターンのドローで
    相手は T004 を引く。引く枚数の決定がプレイヤーごとに独立していることの確認。"""
    e = _setup(rules)
    _cast(e, [True, False, True], [False, False, False])
    assert _zone_defns(e, "hand", 0) == ["T004", "T005"]
    assert _zone_defns(e, "hand", 1) == ["T004"]
    assert _zone_defns(e, "shield", 0) == ["T001"] * 5 + ["T030"]
    assert _zone_defns(e, "shield", 1) == ["T001", "T005"]
    assert _zone_defns(e, "graveyard", 0) == ["T1899"]
    # 自分の山札には T004 が1枚残り、相手の山札には T005・T004・T030 が1枚ずつ残る
    assert _zone_defns(e, "deck", 0).count("T004") == 1
    assert "T005" not in _zone_defns(e, "deck", 0)
    assert "T030" not in _zone_defns(e, "deck", 0)
    assert _zone_defns(e, "deck", 1).count("T005") == 1
    assert _zone_defns(e, "deck", 1).count("T004") == 1
    assert _zone_defns(e, "deck", 1).count("T030") == 1
