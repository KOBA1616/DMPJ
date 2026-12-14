# -*- coding: utf-8 -*-
"""第894弾: alt_cost do ステップの `position` 配線 — ドリフト寄りの最小エンジン修正。

選定（rejects 628件を再センサス。統合作業ブランチ、HEAD ae665aa2 基点）:
- 大半は範囲外: gr_summon 150、hyperdimensional_zone 113、aura 109、
  dragheart 45、hyperdimensional_summon 43、psychic_filter 28、
  out_of_game 23、duelist_link 20、outside_game 12、pandora_shift 4、
  reversal_strike_hyperdimensional 3、dragheart_equip 2、
  hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、
  psychic_chance 1、dragheart_from_hyperspatial 1、aura_filter 1、
  outside_game_pack 1、outside_game_music 1。
- victory_icon_filter / climax_dorongo は rejects から消滅済み。
- copy_abilities (2): 非均一で見送り継続。
- master_j_tornado (2): 同一カード2行だが GR召喚3回を含むため範囲外。
- copy_creature (2) + copy_become (1): 特性コピーの新機構で見送り。
- king_cell (2): 新カードタイプ＋合体召喚で見送り。
- venue_reference (2): partial null・text 空で見送り。
- ignore_spell_effects + infinite_cost_power (2行、多重): partial null・
  名前無しで見送り。
- ore_evolution (1): 物理ギミックで見送り。
- look_replacement (1): 見るイベント自体がエンジンに無く見送り。
- multicolor_mana_buso (1): ドラグハート条項を含むため範囲外。
- soul_evolution (1): ソウル共有の進化照合は別機構のため見送り。
- trigger_negation (1): 誘発の取消機構が無く見送り。
- shield_deck_swap (1): ゾーン交換の新 op が要るため見送り。
- enters_replacement (1): 超次元条項を含むため範囲外。
- wd_field (1): WDフィールドの反転機構のため見送り継続。
- illustrator_filter (1): rarity_filter と同じ写像パターンで書けるが
  pure 1で、本弾の mugon 側が既存形の欠落修正のため見送り（候補として残す）。
- cast_via_named (1): 詠唱経路の記録が要るため見送り。
- mugon_gate_period (1) を選択。対象 dmex07-m06「卍夜の降凰祭」。

第893弾の却下を覆す新証拠:
- alt_cost {do: [...]} は多ゾーン・多ステップ既存（dm26ex3-031 は手札＋bz、
  dmex06-030 は bz＋deck）。
- `position: bottom` は登録済みカード3枚（dm25ex2-cho014、dmex09-004、
  dm26rp3-tr009）の alt_cost do ステップに既にある。
- しかし turn.py の代替コスト支払い経路が ev move に position を渡して
  おらず、ev は既定 top で処理される（events.py:558 は
  ev.get("position", "top") を読む）。よって登録済み3枚は実行時に
  山札の「上」に置かれる潜在不正確さがある。

結論（ドリフト寄りの最小エンジン修正。データ語彙の追加なし）:
- turn.py の alt_cost do 支払いで ev move に
  `"position": st.get("position", "top")` を渡す。
- defs.py で do ステップの任意 `position` を POSITIONS {top, bottom}
  で検証する（未知の値は DefError）。
- schema は alt_cost が `{}` のため再生成しても差分なし。
- 「好きな順序で」は position: bottom かつ count>1 かつ defn が2種以上
  のステップで order_cards 諮問を出し、並べた順に ev を適用する（move
  op と同形）。ask は候補数＝選択数だと選択肢を出さず候補順で返すため、
  順序の選択は order_cards で改めて行う。shuffle 付きは順序をランダム
  化する文言のため対象外。PlayTask に alt_pick（選んだ札。再入用）を追加。
- 新規 state フィールドなし。Rust は従来どおり stale。
- proto T1912（呪文、dmex07-m06 の alt_cost と同一の2ステップ）/
  T1913（クリーチャー、bz 1枚→deck bottom）/
  T1914–T1917（魔導具の支払い札4種）/T1918（クリーチャー、position
  省略＝既定 top の対照）。次の番号: パイロット895 / プロト T1919。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find, full_rules  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent

ALT_1912 = {
    "do": [
        {"zone": "bz", "owner": "you",
         "filter": {"races": ["魔導具"]}, "count": 2,
         "to": "deck", "reason": "put", "position": "bottom"},
        {"zone": "graveyard", "owner": "you",
         "filter": {"races": ["魔導具"]}, "count": 2,
         "to": "deck", "reason": "put", "position": "bottom"},
    ],
}

FORM_1912 = {
    "id": "T1912", "name": "試験・無月の門・終型",
    "types": ["spell"], "civs": ["darkness"], "cost": 8, "mana": 1,
    "alt_cost": copy.deepcopy(ALT_1912),
    "spell": [{"op": "draw", "player": "you", "count": 1}],
    "text": ("無月の門・終：この呪文を、コストを支払うかわりに、自分の魔導具を"
             "バトルゾーンと墓地から２つずつ選び、好きな順序で自分の山札の"
             "一番下に置いて、唱えてもよい。カードを１枚引く。（第894弾）"),
}

FORM_1913 = {
    "id": "T1913", "name": "試験・位置指定型",
    "types": ["creature"], "civs": ["fire"], "cost": 6, "power": 6000,
    "races": ["ジョーカーズ"], "mana": 1,
    "alt_cost": {"do": [{"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]}, "count": 1,
                         "to": "deck", "reason": "put",
                         "position": "bottom"}]},
    "keywords": ["double_breaker"],
    "text": ("コストを支払うかわりに、自分のクリーチャー１体を山札の一番下に"
             "置いて、このクリーチャーを召喚してもよい。（第894弾）"),
}


def _fodder(did, name):
    return {"id": did, "name": name, "types": ["creature"],
            "civs": ["fire"], "cost": 1, "power": 1000,
            "races": ["魔導具"], "text": ""}


FORM_1918 = {
    "id": "T1918", "name": "試験・位置省略型",
    "types": ["creature"], "civs": ["fire"], "cost": 6, "power": 6000,
    "races": ["ジョーカーズ"], "mana": 1,
    "alt_cost": {"do": [{"zone": "bz", "owner": "you",
                         "filter": {"types": ["creature"]}, "count": 1,
                         "to": "deck", "reason": "put"}]},
    "keywords": ["double_breaker"],
    "text": ("コストを支払うかわりに、自分のクリーチャー１体を山札に置いて、"
             "このクリーチャーを召喚してもよい。（第894弾。position 省略＝"
             "既定 top の対照）"),
}

FORMS = {"T1912": FORM_1912, "T1913": FORM_1913,
         "T1914": _fodder("T1914", "試験・魔導具甲"),
         "T1915": _fodder("T1915", "試験・魔導具乙"),
         "T1916": _fodder("T1916", "試験・魔導具丙"),
         "T1917": _fodder("T1917", "試験・魔導具丁"),
         "T1918": FORM_1918}


def _deck_defns(e, p=0):
    return [e.s.cards[c].defn for c in e.zlist("deck", p)]


def _bz_defns(e, p=0):
    return sorted(e.s.cards[c].defn for c in e.zlist("bz", p)
                  if e.s.cards[c].controller == p)


def _play_alt(e, pid, picks, orders=None, limit=500):
    """pid を alt コストで実行する。picks は choose_cards ごとの
    key 部分一致リストの列。orders は order_cards ごとの並べ順
    （key 部分一致リストの列。並べた順＝山札の下での上から下への順）。
    解決後の main/attack で止める。"""
    played = False
    pick_i = 0
    order_i = 0
    orders = orders or []
    start_turn = e.s.turn
    for _ in range(limit):
        if played and e.s.turn != start_turn:
            return None
        d = e.advance()
        if d is None:
            return None
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "charge":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
            continue
        if kind == "choose_cards":
            assert pick_i < len(picks), f"unexpected choose_cards: {keys}"
            want = picks[pick_i]
            pick_i += 1
            idxs = []
            for sub in want:
                hit = [i for i, k in enumerate(keys) if sub in k]
                assert hit, f"{sub} not in {keys}"
                assert hit[0] not in idxs
                idxs.append(hit[0])
            assert len(idxs) == d["min"], (idxs, d["min"], keys)
            e.answer(idxs)
            continue
        if kind == "order_cards":
            assert order_i < len(orders), f"unexpected order_cards: {keys}"
            want = orders[order_i]
            order_i += 1
            idxs = []
            for sub in want:
                hit = [i for i, k in enumerate(keys) if sub in k]
                assert hit, f"{sub} not in {keys}"
                assert hit[0] not in idxs
                idxs.append(hit[0])
            assert len(idxs) == d["min"], (idxs, d["min"], keys)
            e.answer(idxs)
            continue
        if kind == "main" and f"play:{pid}:alt" in keys and not played:
            played = True
            e.answer([keys.index(f"play:{pid}:alt")])
            continue
        if played and kind in ("main", "attack"):
            return d
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d.get("min", 0) == 0:
            e.answer([])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("did not settle")


# ---------- 形 ----------

def test_pilot894_proto_form():
    for did, form in FORMS.items():
        assert find(PROTO, did) == form


def test_pilot894_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot894_bad_position_rejected():
    bad = copy.deepcopy(FORM_1913)
    bad["alt_cost"]["do"][0]["position"] = "middle"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_1913)
    bad2["alt_cost"]["do"][0]["position"] = 123
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


# ---------- 実挙動 ----------

def test_pilot894_spell_alt_cost_puts_bottom(rules):
    """T1912: bz 2枚＋墓地 2枚を山札の一番下に置いて唱える。"""
    e = setup(rules, {"hand": ["T1912"], "bz": ["T1914", "T1915"],
                      "graveyard": ["T1916", "T1917"]}, {})
    _play_alt(e, "T1912", [["bz:T1914:0", "bz:T1915:0"],
                            ["graveyard:T1916:0", "graveyard:T1917:0"]],
              orders=[["bz:T1914:0", "bz:T1915:0"],
                      ["graveyard:T1916:0", "graveyard:T1917:0"]])
    assert any(e.s.cards[c].defn == "T1912"
               for c in e.zlist("graveyard", 0))
    assert _deck_defns(e)[-4:] == ["T1914", "T1915", "T1916", "T1917"]
    assert _bz_defns(e) == []
    assert e.zlist("graveyard", 0) and all(
        e.s.cards[c].defn not in ("T1916", "T1917")
        for c in e.zlist("graveyard", 0)
        if e.s.cards[c].defn != "T1912")


def test_pilot894_order_cards_decides(rules):
    """「好きな順序で」: 選ぶ順ではなく order_cards で並べた順に置かれる。
    選ぶのは正順、並べるのは逆順にして、並べた順が勝つことを確かめる。"""
    e = setup(rules, {"hand": ["T1912"], "bz": ["T1914", "T1915"],
                      "graveyard": ["T1916", "T1917"]}, {})
    _play_alt(e, "T1912", [["bz:T1914:0", "bz:T1915:0"],
                            ["graveyard:T1916:0", "graveyard:T1917:0"]],
              orders=[["bz:T1915:0", "bz:T1914:0"],
                      ["graveyard:T1917:0", "graveyard:T1916:0"]])
    assert _deck_defns(e)[-4:] == ["T1915", "T1914", "T1917", "T1916"]


def test_pilot894_creature_alt_cost_puts_bottom(rules):
    """T1913: bz のクリーチャー1体を山札の一番下に置いて召喚する。"""
    e = setup(rules, {"hand": ["T1913"], "bz": ["T1914"]}, {})
    _play_alt(e, "T1913", [["bz:T1914:0"]])
    assert "T1913" in _bz_defns(e)
    assert _deck_defns(e)[-1] == "T1914"


def test_pilot894_default_position_is_top(rules):
    """T1918（position 省略）: 既定は山札の上。"""
    e = setup(rules, {"hand": ["T1918"], "bz": ["T1914"]}, {})
    _play_alt(e, "T1918", [["bz:T1914:0"]])
    assert "T1918" in _bz_defns(e)
    assert _deck_defns(e)[0] == "T1914"


def test_pilot894_registered_dmex09_004_puts_bottom():
    """登録済み dmex09-004（3ステップ全て position: bottom）:
    bz→シールド→手札の順に山札の一番下へ。converted 込みの full_rules
    を使う（session の rules は converted 無しのため）。"""
    e = setup(full_rules(), {"hand": ["dmex09-004", "T1916"], "bz": ["T1914"],
                             "shield": ["T1915"]}, {})
    _play_alt(e, "dmex09-004", [["bz:T1914:0"], ["shield"],
                                 ["hand:T1916:0"]])
    assert "dmex09-004" in _bz_defns(e)
    assert _deck_defns(e)[-3:] == ["T1914", "T1915", "T1916"]
