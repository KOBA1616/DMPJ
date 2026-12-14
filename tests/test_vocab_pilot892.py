# -*- coding: utf-8 -*-
"""第892弾: execute_replacement_to_mana（相手の非クリーチャー実行をマナへ置換）— 新規語彙。

選定（rejects 631件を再センサス。統合ブランチ、HEAD 8a520f87 基点）:
- 大半は範囲外: gr_summon 150、aura 109、hyperdimensional_zone 106(+7)、
  dragheart 45、hyperdimensional_summon 42、psychic_filter 27、out_of_game 23、
  duelist_link 20、outside_game 12、pandora_shift 4、reversal_strike_hyperdimensional
  2(+1)、dragheart_equip 2、hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、
  psychic_chance 1、dragheart_from_hyperspatial 1、aura_filter 1、
  outside_game_pack 1、outside_game_music 1。
- victory_icon_filter / climax_dorongo は rejects から消滅済み。
- copy_abilities (2): 非均一（期間つき付与と常在型の取得）で見送り継続。
- master_j_tornado (2): 同一カード2行だが GR召喚3回を含むため範囲外で見送り。
- rarity_filter (2) / illustrator_filter (1): rarity / illustrator は
  converted に無く、実行時カードに載せるにはデータ模型の追加が要るため見送り。
- copy_creature (2) + copy_become (1): 「選んだクリーチャーになる」は特性コピー
  の新機構で、最小語彙ではないため見送り。
- king_cell (2): 新カードタイプ＋合体召喚で見送り。
- venue_reference (2): partial null・text 空でデータ欠落のため見送り。
- infinite_cost_power + ignore_spell_effects (2行、多重): partial null・名前無しで
  ムゲンクライムと無視条項の複合のため見送り。
- ore_evolution (1): 物理ギミックで再現不可のため見送り。
- look_replacement (1): 見るイベント自体がエンジンに無く見送り。
- multicolor_mana_buso (1): ドラグハート条項を含むため範囲外で見送り。
- soul_evolution (1): ソウル共有の進化照合は別機構のため見送り。
- mugon_gate_period (1): 代替コスト＋多ゾーン参照で重いため見送り。
- trigger_negation (1): 誘発の打ち消しは収集時諮問の新設が要るため見送り。
- shield_deck_swap (1): ゾーン交換の新 op が要るため見送り。
- enters_replacement (1): 超次元条項を含むため範囲外。
- wd_field (1): WDフィールドの反転機構のため見送り継続。
- execute_replacement_to_mana (pure 1 + 多重 1) を選択。
  dm25ex1-secchosp4「うららかもも＆ミノマル」（pure 1、alias dm25ex1-secsp4 /
  dm25ex1-sp4）、dm25rp4-025「デル・フィンの虹勲章」（多重、
  keep_selection_destroy_rest と併存）。

結論（新規語彙）:
- when.event `"execute"`（defs EVENTS に追加、schema 再生成で差分1行）。
- h_play の最終段（支払い完了後、実行タスクを積む前）に置換ゲートを新設:
  `_execute_replacement`（events.py、_replacement と同形の諮問。ターン・
  プレイヤー→非ターンの順、once_per_turn は turn_counters の
  `once:replace:<cid>:<gen>:<i>`、optional は decline 選択肢、if 条件も
  評価する）。置換されたら instead を積み、実行せずに抜ける（コストは
  支払い済みのまま）。_replacement と違い、包む event タスクが無いため
  instead は capture なしの子タスクとして積む（capture は applying 中の
  event タスクを要する h_capture が前提のため、ここで使うと
  StopIteration になる）。no_replace は _replacement と同じく付ける。
- 置換の instead は `{op: move, select: {ref: event.subject}, to: mana,
  reason: put}`（event.subject の参照は確立形。selectors.py:1008）。
- 新規 state フィールドなし（turn_counters は既存）。Rust は従来どおり
  stale（実 execute イベントは ev_task としては流れないため Rust の
  イベント処理には影響しない。test_rust_schema_sync は EVENTS を見ない）。
- proto T1902（置換クリーチャー、once_per_turn）/ T1903（置換タマシード、
  タップ条件つき）/ T1904（素のタマシード）/ T1905（素のクリーチャー）。
  次の番号: パイロット893 / プロト T1906。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent

REPLACE_ABILITY = {
    "kind": "replace", "optional": True, "once_per_turn": True,
    "when": {"event": "execute", "player": "opp",
             "subject": {"filter": {"not_types": ["creature"]}}},
    "instead": [{"op": "move", "select": {"ref": "event.subject"},
                 "to": "mana", "reason": "put"}],
}

FORM_1902 = {
    "id": "T1902", "name": "試験・実行置換クリーチャー型",
    "types": ["creature"], "civs": ["nature"],
    "cost": 3, "power": 2000, "races": ["テスト"],
    "text": ("各ターンに一度、相手がクリーチャーではないカードを実行する時、"
             "かわりにそのカードを持ち主のマナゾーンに置いてもよい。（第892弾）"),
    "abilities": [copy.deepcopy(REPLACE_ABILITY)],
}

FORM_1903 = {
    "id": "T1903", "name": "試験・実行置換タマシード型",
    "types": ["tamaseed"], "civs": ["light"],
    "cost": 2, "races": ["テスト"],
    "text": ("各ターンに１度、相手がクリーチャーではないカードを実行する時、"
             "このエレメントがタップしていれば、かわりにそのカードを持ち主の"
             "マナゾーンに置いてもよい。（第892弾）"),
    "abilities": [dict(copy.deepcopy(REPLACE_ABILITY), **{"if": {"tapped": True}})],
}

FORM_1904 = {
    "id": "T1904", "name": "試験・タマシード型",
    "types": ["tamaseed"], "civs": ["nature"],
    "cost": 1, "races": ["テスト"],
    "text": "",
}

FORM_1905 = {
    "id": "T1905", "name": "試験・クリーチャー型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 1, "power": 1000, "races": ["テスト"],
    "text": "",
}

FORMS = {"T1902": FORM_1902, "T1903": FORM_1903,
         "T1904": FORM_1904, "T1905": FORM_1905}


def _zone_defns(e, zone, p):
    # bz は共有ゾーンのためコントローラーで絞る（第891弾の _bz と同じ）。
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _tapped(e, zone, p, defn):
    return [e.s.cards[c].tapped for c in e.zlist(zone, p)
            if e.s.cards[c].defn == defn]


def _play(e, pid, replace=None, player=0, limit=500):
    """player が pid を main で実行する。replace は choose_replacement で
    選ぶキー（'replace:...' / 'decline'。None なら出た時点で失敗）。
    実行が終わり次の main/attack 決定が出たら (d, seen_kinds) を返す。
    手札が空だと main は自動 pass されて決定が出ない（第890弾の注意）ため、
    ターンが進んだ時点でも止める（once 印はターン開始で消えるので、
    ターンをまたぐと検証できない）。"""
    seen = []
    played = False
    start_turn = e.s.turn
    for _ in range(limit):
        if played and e.s.turn != start_turn:
            return None, seen
        d = e.advance()
        if d is None:
            return None, seen
        seen.append(d["kind"])
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
            continue
        if d["kind"] == "main" and d["player"] == player \
                and f"play:{pid}" in keys and not played:
            played = True
            e.answer([keys.index(f"play:{pid}")])
            continue
        if d["kind"] == "pay_mana":
            e.answer([0])
            continue
        if d["kind"] == "choose_replacement":
            assert replace is not None, \
                f"unexpected choose_replacement: {keys}"
            e.answer([keys.index(replace)])
            continue
        if d["kind"] in ("main", "attack") and e.s.turn == start_turn:
            # 同じターン内の main/attack でのみ止める。相手ターンに入って
            # からの main/attack で止めると once 印が消えている。
            return d, seen
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d.get("min", 0) == 0:
            e.answer([])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("play did not settle")


def _drive_to_p1_main(e, pid, limit=800):
    """p1 の main 決定（play:pid あり）まで進める。見た (kind, player) を返す。"""
    seen = []
    for _ in range(limit):
        d = e.advance()
        if d is None:
            return None, seen
        seen.append((d["kind"], d["player"]))
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and d["player"] == 1 \
                and f"play:{pid}" in keys:
            return d, seen
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d.get("min", 0) == 0:
            e.answer([])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("no p1 main")


# ---------- 形 ----------

def test_pilot892_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot892_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot892_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1902, FORM_1903):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot892_bad_event_rejected():
    bad = copy.deepcopy(FORM_1902)
    bad["abilities"][0]["when"]["event"] = "execut"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot892_spell_redirected(rules):
    """相手の呪文は置換されマナへ行き、解決しない（ドロー無し）。
    支払ったマナはタップされたまま。once 印が付く。"""
    e = setup(rules, {"hand": ["T003"], "mana": ["T003", "T003"]},
              {"bz": ["T1902"]}, seed=892)
    _, seen = _play(e, "T003", replace="replace:T1902:0")
    assert seen.count("choose_replacement") == 1
    assert _zone_defns(e, "hand", 0) == []
    assert _zone_defns(e, "mana", 0) == ["T003", "T003", "T003"]
    assert sorted(_tapped(e, "mana", 0, "T003")) == [False, True, True]
    assert _zone_defns(e, "graveyard", 0) == []
    assert _zone_defns(e, "bz", 1) == ["T1902"]
    # once 印（turn_counters）はターン開始で消えるため、置換直後の
    # ターンをまたいだ後には読めない。once の挙動は
    # test_pilot892_once_per_turn で行動として検証する。


def test_pilot892_spell_declined(rules):
    """置換を断れば呪文は通常どおり解決する（ドロー2枚、墓地へ）。"""
    e = setup(rules, {"hand": ["T003"], "mana": ["T003", "T003"]},
              {"bz": ["T1902"]}, seed=892)
    _, seen = _play(e, "T003", replace="decline")
    assert seen.count("choose_replacement") == 1
    assert _zone_defns(e, "hand", 0) == ["T001", "T001"]
    assert _zone_defns(e, "graveyard", 0) == ["T003"]
    assert _zone_defns(e, "mana", 0) == ["T003", "T003"]


def test_pilot892_creature_not_redirected(rules):
    """クリーチャーの召喚は置換されない（置換の諮問自体が出ない）。"""
    e = setup(rules, {"hand": ["T1905"], "mana": ["T1905"]},
              {"bz": ["T1902"]}, seed=892)
    _, seen = _play(e, "T1905", replace=None)
    assert "choose_replacement" not in seen
    assert _zone_defns(e, "bz", 0) == ["T1905"]
    assert _zone_defns(e, "mana", 0) == ["T1905"]


def test_pilot892_tamaseed_redirected(rules):
    """タマシードの実行も置換されマナへ行く（バトルゾーンに出ない）。"""
    e = setup(rules, {"hand": ["T1904"], "mana": ["T1904"]},
              {"bz": ["T1902"]}, seed=892)
    _, seen = _play(e, "T1904", replace="replace:T1902:0")
    assert seen.count("choose_replacement") == 1
    assert _zone_defns(e, "bz", 0) == []
    assert _zone_defns(e, "mana", 0) == ["T1904", "T1904"]


def test_pilot892_once_per_turn(rules):
    """同じターンの2枚目の呪文は置換されない（once 印のため諮問が出ない）。"""
    e = setup(rules, {"hand": ["T003", "T003"],
                      "mana": ["T003"] * 5},
              {"bz": ["T1902"]}, seed=892)
    _, seen1 = _play(e, "T003", replace="replace:T1902:0")
    assert seen1.count("choose_replacement") == 1
    assert _zone_defns(e, "mana", 0) == ["T003"] * 6
    assert _zone_defns(e, "hand", 0) == ["T003"]
    _, seen2 = _play(e, "T003", replace=None)
    assert "choose_replacement" not in seen2
    assert _zone_defns(e, "hand", 0) == ["T001", "T001"]
    assert _zone_defns(e, "graveyard", 0) == ["T003"]
    assert _zone_defns(e, "mana", 0) == ["T003"] * 6


def test_pilot892_tamaseed_untapped_no_replace(rules):
    """タップ条件つき置換：発生源がアンタップなら諮問が出ない。"""
    e = setup(rules, {"hand": ["T003"], "mana": ["T003", "T003"]},
              {"bz": ["T1903"]}, seed=892)
    _, seen = _play(e, "T003", replace=None)
    assert "choose_replacement" not in seen
    assert _zone_defns(e, "hand", 0) == ["T001", "T001"]
    assert _zone_defns(e, "graveyard", 0) == ["T003"]


def test_pilot892_tamaseed_tapped_replaces(rules):
    """タップ条件つき置換：発生源がタップしていれば置換される。"""
    e = setup(rules, {"hand": ["T003"], "mana": ["T003", "T003"]},
              {"bz": ["T1903"]}, seed=892)
    src = next(c for c in e.zlist("bz", 1)
               if e.s.cards[c].defn == "T1903")
    e.s.mut_card(src).tapped = True
    _, seen = _play(e, "T003", replace="replace:T1903:0")
    assert seen.count("choose_replacement") == 1
    assert _zone_defns(e, "hand", 0) == []
    assert _zone_defns(e, "mana", 0) == ["T003", "T003", "T003"]
    assert _zone_defns(e, "graveyard", 0) == []


def test_pilot892_own_cast_not_replaced(rules):
    """自分の実行は置換されない（when player: opp のため）。"""
    e = setup(rules, {},
              {"bz": ["T1902"], "hand": ["T003"],
               "mana": ["T003", "T003"]}, seed=892)
    _, seen = _drive_to_p1_main(e, "T003")
    assert ("choose_replacement", 1) not in seen
    _, seen2 = _play(e, "T003", replace=None, player=1)
    assert "choose_replacement" not in seen2
    # ターン開始のドロー1枚＋呪文のドロー2枚。
    assert _zone_defns(e, "hand", 1) == ["T001", "T001", "T001"]
    assert _zone_defns(e, "graveyard", 1) == ["T003"]
