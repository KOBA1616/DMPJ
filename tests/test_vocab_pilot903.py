# -*- coding: utf-8 -*-
"""語彙パイロット第903弾: evolve_as_any_civ_race（超魂X「好きな文明の好きな種族であるかのように進化」）— ドリフト寄りの最小エンジン修正。

対象 dm25ex1-089「ビッグバン・ラピア」(pure 1、gap evolve_as_any_civ_race)。
公式テキスト:「このクリーチャーを、自分の墓地またはマナゾーンから召喚してもよい。
超魂X（これがクリーチャーの下にあれば、そのクリーチャーにも以下の能力を与える）
このクリーチャーが、好きな文明の好きな種族であるかのように、このクリーチャーから
フェニックス・クリーチャーを進化させてもよい。」
partial には summon_from_graveyard＋summon_from_mana（確立済み）、power 5000、
races ファイアー・バード／フュージョナー、civs darkness/fire/nature、cost 3、mana 1 が銀行済み。

設計: データ語彙の追加なし。確立済みの evolve_base_any（第232弾）＋evolve_civ_any
（第304弾）の許可に、進化するカードを絞る other フィルタ {races: [フェニックス]} を
付けた choukon static を超魂Xの付与形（第126弾）で書く。

エンジン側の変更2件（いずれも実測に基づく最小修正）:
(1) _evo_match は permits を other 無しで呼ぶため、other 付きの許可が無制限に効いて
しまう（第894弾の position 不具合と同類の潜在不正確さ）。進化するカードを other として
渡す配線が要る。_evo_sources / _evo_v_ready / h_play の進化V経路 / h_put_stacked の
2箇所 / selectors の evo_source_of・evolves_from に _evo_match を OR で追加する形で通す。
other 無しの呼び出しは従来どおり（permits の other=None は後方互換）。
(2) カード自身の choukon 印つき常在型が、自分が一番上（下に無い状態）の時にも自分自身に
適用される。実測: 登録済み dm25rp4-028（印刷パワー0）は一番上で chars パワー 6000 に
なる。超魂Xは「下にあれば、上のクリーチャーに与える」能力であり、魂カード自身には働かない。
abilities() から自身の choukon 印つき能力を除き、下のカードのものだけを一番上の
クリーチャーへ負の添字で追加する（第26弾の設計どおり）。これによりラピア自身は許可を
得ず、ラピアを下に持つクリーチャーだけがフェニックス進化の許可を得る。
（2026-12-16 koba 判断で (2) を戻した: 超魂Xの能力は札自身にも働く。ラピア自身も許可を持つ。
コピーで写す時に choukon 能力を除く扱い（become・copy_abilities）は変えていない。）

選定（rejects 618件を再センサス。統合作業ブランチ、HEAD cc8a64cd 基点）:
大半は範囲外（gr_summon 150、hyperdimensional_zone 113、aura 109、dragheart 45、
hyperdimensional_summon 43、psychic_filter 28、out_of_game 23、duelist_link 20、
outside_game 12、pandora_shift 4、reversal_strike_hyperdimensional 3、dragheart_equip 2、
hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、psychic_chance 1、
dragheart_from_hyperspatial 1、aura_filter 1、outside_game_pack 1、outside_game_music 1）。
多重ギャップ行は18件。
却下継続: oni_time (1、鬼タイム機構そのものが未実装）、grant_hyper_energy (1、ハイパー
エナジー支払い機構未実装）、final_revolution_game_used (1、ゲーム単位の使用追跡が要る
上に partial の他の条項も未銀行）、copy_abilities (2、非均一）、master_j_tornado (2、
GR含むため範囲外）、king_cell (2、新タイプ＋合体）、venue_reference (2、データ欠落）、
ignore_spell_effects＋infinite_cost_power (2、多重・partial null）、ore_evolution (1、
物理ギミック）、look_replacement (1、見るイベント無し）、multicolor_mana_buso (1、
ドラグハート含む）、soul_evolution (1、別機構）、trigger_negation (1、取消機構無し）、
enters_replacement (1、超次元）、wd_field (1、反転機構）、master_gods (1）、
super_s_back (1）、extra_turn_restriction (1）、puzzle (1）、climax_dorongo (1）、
forbidden (1）、effect_negation (1）。
"""
import yaml

import pytest

from conftest import setup

from dmsim.cards.defs import DefError, load_tables, parse_card

TABLES = load_tables()


def _rules():
    from dmsim.base.workspace import load_rules
    return load_rules()


def _proto_card(cid):
    d = yaml.safe_load(open("data/cards/proto.yaml"))["cards"]
    return next(c for c in d if c["id"] == cid)


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _by_defn(e, zone, p, defn):
    return next(c for c in e.zlist(zone, p) if e.cdef(c).id == defn)


def _stack(e, top_defn, under_defn):
    """top_defn の下に under_defn を重ねる（test_vocab_from_under.py の _stack と同形）。"""
    top = _by_defn(e, "bz", 0, top_defn)
    und = _by_defn(e, "bz", 0, under_defn)
    e.s.cards[top].under = [und]
    e.s.cards[und].top_of = top
    return top


def _drive_to_main(e, want_key, max_steps=60):
    """want_key（play: で始まるキー）が main 選択肢に出るまで進める。出なければ None。"""
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main":
            if any(k.startswith(want_key) for k in keys):
                return d, keys
            e.answer([keys.index("pass")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return None, None


def _finish_play(e, max_steps=80):
    for _ in range(max_steps):
        d = e.advance()
        if d is None:
            return
        keys = [o["key"] for o in d["options"]]
        if d["kind"] in ("pay_mana", "choose_evo_source"):
            e.answer(list(range(d["min"])))
        elif d["kind"] == "main":
            return
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))


def _waived_setup(hand, mana=None):
    """T1963（進化元）の下に T1962（ラピア）を重ねた盤面。手札に進化クリーチャー。"""
    e = setup(_rules(), {"bz": ["T1963", "T1962"], "hand": [hand],
                         "mana": (mana or ["T551"] * 4)}, {})
    _stack(e, "T1963", "T1962")
    return e


# ---------- 形 ----------

def test_form_parses():
    d = parse_card(_proto_card("T1962"), TABLES)
    assert d.civs == ["darkness", "fire", "nature"]
    assert d.cost == 3 and d.power == 5000
    assert d.races == ["ファイアー・バード", "フュージョナー"]
    assert "summon_from_graveyard" in d.keywords and "summon_from_mana" in d.keywords
    choukon = [ab for ab in d.abilities if ab.get("choukon")]
    assert len(choukon) == 1 and choukon[0]["kind"] == "static"
    assert choukon[0]["mod"] == {"allow": [
        {"action": "evolve_base_any", "other": {"races": ["フェニックス"]}},
        {"action": "evolve_civ_any", "other": {"races": ["フェニックス"]}}]}
    for cid, races in (("T1964", ["フェニックス"]), ("T1965", ["ドラゴン"]),
                       ("T1966", ["フェニックス"]), ("T1967", ["ドラゴン"])):
        dd = parse_card(_proto_card(cid), TABLES)
        assert "evolution" in dd.types and dd.races == races and dd.evolve_from


def test_other_filter_validated():
    """other フィルタは races のみ（未知のキーは DefError）。"""
    base = {"id": "test-903", "name": "試験", "types": ["creature"], "civs": ["fire"],
            "cost": 3, "power": 3000, "races": ["テスト"], "text": "",
            "source": {"official": "test-903", "review": "pending"},
            "abilities": [{"kind": "static", "choukon": True, "affects": "self",
                           "mod": {"allow": [{"action": "evolve_base_any",
                                             "other": {"bogus": [1]}}]}}]}
    with pytest.raises(DefError):
        parse_card(base, TABLES)


# ---------- 実挙動 ----------

def test_phoenix_evolves_from_waived_base():
    e = _waived_setup("T1964")
    d, keys = _drive_to_main(e, "play:T1964")
    assert d is not None
    e.answer([next(i for i, k in enumerate(keys) if k.startswith("play:T1964"))])
    _finish_play(e)
    assert "T1964" in _defns(e, "bz", 0)
    top = _by_defn(e, "bz", 0, "T1964")
    assert [e.s.cards[u].defn for u in e.s.cards[top].under] == ["T1963", "T1962"]


def test_non_phoenix_rejected():
    # other {races: [フェニックス]} はドラゴン進化には当たらない
    e = _waived_setup("T1965")
    d, keys = _drive_to_main(e, "play:T1965", max_steps=10)
    assert d is None


def test_civ_filter_phoenix_evolves():
    # 文明指定の進化も、evolve_civ_any の other がフェニックスに当たれば置ける
    e = _waived_setup("T1966", mana=["T009"] * 4)
    d, keys = _drive_to_main(e, "play:T1966")
    assert d is not None
    e.answer([next(i for i, k in enumerate(keys) if k.startswith("play:T1966"))])
    _finish_play(e)
    assert "T1966" in _defns(e, "bz", 0)


def test_civ_filter_non_phoenix_rejected():
    e = _waived_setup("T1967", mana=["T009"] * 4)
    d, keys = _drive_to_main(e, "play:T1967", max_steps=10)
    assert d is None


def test_rapia_itself_has_permit():
    # ラピア自身（一番上）も超魂Xの許可を持つ（koba 判断 2026-12-16: 超魂Xは札自身にも働く）。
    # 自分自身からフェニックスへ進化できる
    e = setup(_rules(), {"bz": ["T1962"], "hand": ["T1964"], "mana": ["T551"] * 4}, {})
    rapia = _by_defn(e, "bz", 0, "T1962")
    allow = e.chars_ro(rapia).get("allow") or []
    assert any(isinstance(a, dict) and a.get("action") in ("evolve_base_any", "evolve_civ_any")
               for a in allow)
    d, keys = _drive_to_main(e, "play:T1964", max_steps=10)
    assert d is not None


def test_plain_base_rejected():
    # 対照: ラピアを下に持たない進化元からは置けない
    e = setup(_rules(), {"bz": ["T1963"], "hand": ["T1964"], "mana": ["T551"] * 4}, {})
    d, keys = _drive_to_main(e, "play:T1964", max_steps=10)
    assert d is None


def test_soul_static_applied_to_soul_itself():
    # 第26弾の T1412（choukon static grant blocker）: 魂カード自身が一番上の時もブロッカーを持つ
    # （koba 判断 2026-12-16: 超魂Xは札自身にも働く）
    e = setup(_rules(), {"bz": ["T1412"]}, {})
    t = _by_defn(e, "bz", 0, "T1412")
    assert "blocker" in e.chars_ro(t)["keywords"]
