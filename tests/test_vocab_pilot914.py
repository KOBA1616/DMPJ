# -*- coding: utf-8 -*-
"""第914弾: 墓地へのムゲンクライム付与＋闇ドラゴンへのセイバー付与
（dmex19-007「∞大龍 ゲンムエンペラー」）— 新 mod キー `mugen_climb`＋
turn.py の付与形参照（第822弾の galaxy_shield と同形）。

選定（rejects 607件を再センサス。統合ブランチ、HEAD 5cbfd40e 基点）:
- 大半は範囲外: gr_summon 150、hyperdimensional_zone 113、aura 109、dragheart 45、
  hyperdimensional_summon 43、psychic_filter 28、out_of_game 23、duelist_link 20、
  outside_game 12、pandora_shift 4、reversal_strike_hyperdimensional 3、
  dragheart_equip 2、hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、
  psychic_chance 1、aura_filter 1、outside_game_pack 1、outside_game_music 1。
  pure-1行589件、多重17件、gap空1件（dmex17-032、ドラグハート装備で範囲外）。
- 却下継続（第910・912弾の記録＋再確認）: copy_abilities (2、期間つき付与と
  常在型の取得で非均一）、master_j_tornado (2、GR召喚3回を含むため範囲外）、
  king_cell (2、新カードタイプ＋合体召喚）、venue_reference (2、partial null・
  text 空でデータ欠落）、infinite_cost_power＋ignore_spell_effects（多重2、
  partial null。「多色ではない能力と呪文の効果を無視」は別機構）、ore_evolution
  (1、物理ギミック）、look_replacement (1、見るイベント自体がエンジンに無い）、
  multicolor_mana_buso (1、ドラグハート条項を含むため範囲外）、soul_evolution
  (1、ソウル共有の進化照合は別機構。並行する第913弾エージェントが実施中）、
  enters_replacement (1、超次元条項を含むため範囲外）、wd_field (1、WDフィー
  ルドの反転機構）、super_s_back (1、ドラグハート条項を含むため範囲外）、
  extra_turn_restriction (1、セイバー対象が ??? でデータ欠落）、puzzle (1、
  □□□□ で文面欠落）、forbidden (1、禁断の封印・裏返し機構）、double_power
  (1、第2条項が他カードのテキスト改変）、battle_power_external_count (1、
  実在の登録者数）、activate_when_can_attack (1、dmc60-011)、
  holy_field_grant_unspecified（「能力を持つ」が不特定）、
  distinct_soul_count_condition (1)、opponent_chooses_unused_mode (1、
  GR・サイキックの選択肢を含むため範囲外）、ddd_conditional_grant (1)、
  jigoku_henrei (1)、wondouble (1)、ninja_k (1、跳次元召喚＝超次元条項を
  含むため範囲外）、win_replacement_grandchild (1、現実の孫関係で表せない）、
  discard_replacement_summon (1、op discard 自体が未実装の前提債務あり）、
  sst_as_if_no_shield (1)、janken 系 3（janken_streak_count／
  janken_text_filter／janken_win_hand_event）、real_world_weather_condition
  (1、現実条件で表せない）、seal_protection＋hyperdimensional_zone（多重・
  超次元つき）、first_time_be_chosen_protection＋mana_treat_as_all_civs
  （多重・dm23ex3-005。呪文詠唱時の無色マナ全文明扱いは支払い経路の別機構で
  重い）、g_link_360＋name_addition（多重・dmx15-002。G・リンク360の専用
  手順＋名前追加は別機構）、infinite_cost＋opponent_order_deck_bottom＋
  spell_resolve_to_deck_bottom（多重3・dmrp16-008）。
- 選定: dmex19-007「∞大龍 ゲンムエンペラー」（多重 2: grant_mugen_climb＋
  saver_race_grant）。第912弾で「却下継続（多重）」とだけ記録されていたが、
  不可能と実測されたわけではない。本弾で両条項とも確立形の合成で解けること
  を実測した。

設計（新 mod キー＋最小エンジン修正。第822弾の galaxy_shield と同形）:
- セイバー付与はドリフト寄り: mod.gain で確立済みのセイバー置換形
  （dm05-050 の move {reason: destroy, select: {ref: self}}＋when
  {event: move, from: bz, subject: {filter, owner: you}, to: graveyard}）
  を与える。対象は「闇のドラゴン」＝filter {civs: [darkness], race_has:
  ドラゴン, types: [creature]}。第912弾で abilities() の gain は bz の
  カードに届くことが実測済みで、_replacement は bz_tops の発生源から
  abilities(src, "replace") を集めるため、付与された replace も諮問される。
  （第912弾の手札限定の caveat は本弾の付与先が bz のため対象外。）
- ムゲンクライム付与は新 mod キー `mugen_climb {tap, cost, civs}`（面宣言
  と同形）: defs.py（MOD_KEYS＋mod() 検証。面宣言の検証と同一条件）、
  schema.py（mod properties に明示。card.schema.json 再生成）、core.py
  （chars テンプレートの封印分岐＋集約。第822弾の galaxy_shield と同じ
  2箇所）、turn.py（手札ループ・墓地ループ・climb 選択肢の実行分岐・
  h_play の climb タップ分岐の4箇所で `f.mugen_climb or
  chars_ro(cid).get("mugen_climb")` を見る）。新規 state フィールドなし、
  Rust は従来どおり stale（chars は Python 側の集約で、galaxy_shield と
  同じく Rust の対象外）。
- partial の出た時ミルは op: mill のままでは登録できない（第765弾の
  潜伏債務：op mill／discard は OPS 未登録で実行時に KeyError）。第765弾
  の確立形 move {select: {zone: deck, owner: you, from_top: 8}, to:
  graveyard, reason: put} に書き換える（partial の断片の置き換え）。
- 付与されるムゲンクライムは [dd03]＝{tap: 3, cost: 3, civs: [darkness]}
  （partial の本体 [dd04]＝{tap: 4, cost: 4, civs: [darkness]} と同形）。

並行作業の扱い（重要）:
- 本弾は親タスクでは第913弾として指示されたが、着手後に同一ツリーで
  別の第913弾エージェント（soul_evolution、ファイナル・ドッペル型）が
  proto T2012〜T2015・dataaudit.py・events.py・selectors.py・turn.py
  （_evo_match の env 受け渡し）を未コミットで作業中であることを確認した。
  第908弾の前例（並行907弾との衝突を避けて改番）に従い、本弾は第914弾
  として実施し、proto は T2016〜T2020、テストは test_vocab_pilot914*.py
  を使う。コミットには自分のファイルだけをステージすること（proto.yaml
  等は git apply --cached で分割する）。並行913弾のファイルは変更しない
  こと。並行作業の編集中に pytest が走ると読み込み時点の版で落ちること
  があるため、失敗時は再実行で確認すること。

結論（新規語彙＋最小エンジン修正）:
- proto T2016（dmex19-007 形）/T2017（闇ドラゴンバニラ・コスト3）/
  T2018（闇非ドラゴンバニラ・コスト2）/T2019（火ドラゴンバニラ・コスト2）/
  T2020（火アタッカー・コスト3・パワー5000）。次の番号: パイロット915／
  プロト T2021。
- テスト駆動の罠: (1) クリーチャーへの攻撃は既定でタップ状態のものだけ
  （505.2）。セイバー試験では対象をターン1に攻撃させてタップさせてから
  ターン2に相手が攻撃する（第911弾の罠と同系）。(2) pay_mana は選択肢
  1通りなら決定を出さない（core.py:1341）ため支払いはタップ枚数で確かめる
  こと。(3) choose_replacement のキー添字は付与能力が負の添字のため
  'replace:T2018:-1' の形になる（raw の能力番号ではない）。ドライバは
  前方一致で拾うこと。(4) ターン1にドローはない。(5) 置換の諮問順は
  ターン・プレイヤー→非ターン・プレイヤーのため、相手ターン中の破壊でも
  自分のセイバーは諮問される（先に相手の置換が無ければそのまま自分の番）。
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

TEXT_GENMU = ("ムゲンクライム ４（自分のクリーチャーを４体タップし、 [dd04]支払って、このクリーチャーを自分の手札または墓地から召喚してもよい）\n"
              "W・ブレイカー\n"
              "このクリーチャーが出た時、自分の山札の上から８枚を墓地に置いてもよい。\n"
              "自分の墓地にあるクリーチャーすべてに「ムゲンクライム [dd03]」を与える。\n"
              "自分のクリーチャーすべてに「セイバー：闇のドラゴン」を与える。（自分の闇のドラゴンが破壊される時、かわりに自分の「セイバー：闇のドラゴン」を持つクリーチャーを１体破壊してもよい）")


def _enter_trigger():
    return {"kind": "trigger",
            "when": {"event": "move", "to": "bz", "subject": "self"},
            "effect": [{"op": "may",
                        "body": [{"op": "move",
                                  "select": {"zone": "deck", "owner": "you",
                                             "from_top": 8},
                                  "to": "graveyard", "reason": "put"}]}]}


def _saver():
    return {"kind": "replace", "optional": True,
            "when": {"event": "move", "from": "bz",
                     "subject": {"filter": {"civs": ["darkness"],
                                            "race_has": "ドラゴン",
                                            "types": ["creature"]},
                               "owner": "you"},
                     "to": "graveyard"},
            "instead": [{"op": "move", "reason": "destroy",
                         "select": {"ref": "self"}, "to": "graveyard"}]}


def _climb_grant_static():
    return {"kind": "static",
            "affects": {"zone": "graveyard", "owner": "you",
                        "filter": {"types": ["creature"]}},
            "mod": {"mugen_climb": {"tap": 3, "cost": 3,
                                     "civs": ["darkness"]}}}


def _saver_grant_static():
    return {"kind": "static",
            "affects": {"zone": "bz", "owner": "you",
                        "filter": {"types": ["creature"]}},
            "mod": {"gain": [_saver()]}}


def _creature(did, name, civs, cost, power, races):
    return {"id": did, "name": name, "types": ["creature"], "civs": civs,
            "cost": cost, "power": power, "races": races, "mana": 1,
            "text": ""}


FORM_2016 = {
    "id": "T2016", "name": "試験・ゲンムエンペラー型",
    "types": ["creature"], "civs": ["darkness"],
    "cost": 8, "power": 8888, "races": ["∞・ドラゴン", "チーム零"],
    "mana": 1,
    "mugen_climb": {"tap": 4, "cost": 4, "civs": ["darkness"]},
    "keywords": ["double_breaker"],
    "text": TEXT_GENMU,
    "abilities": [_enter_trigger(), _climb_grant_static(),
                  _saver_grant_static()],
}

FORMS = {
    "T2016": FORM_2016,
    "T2017": _creature("T2017", "試験・闇ドラゴン型", ["darkness"], 3, 3000,
                       ["ドラゴン"]),
    "T2018": _creature("T2018", "試験・闇非ドラゴン型", ["darkness"], 2, 2000,
                       ["デーモン・コマンド"]),
    "T2019": _creature("T2019", "試験・火ドラゴン型", ["fire"], 2, 2000,
                       ["ドラゴン"]),
    "T2020": _creature("T2020", "試験・アタッカー型", ["fire"], 3, 5000,
                       ["ジャイアント"]),
}


def _defns(e, zone, p):
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _tapped_mana(e, p):
    return sum(1 for c in e.zlist("mana", p) if e.s.cards[c].tapped)


def _tapped_bz(e, p):
    return sum(1 for c in e.zlist("bz", p)
               if e.s.cards[c].controller == p and e.s.cards[c].tapped)


def _answer(e, d, st):
    keys = [o["key"] for o in d["options"]]
    k = d["kind"]
    if k == "main":
        played = st.setdefault("played", [])
        specs = st.get("play_specs")
        if specs is None:
            specs = [{"player": st.get("play_player", 0),
                      "keys": st.get("play_keys", []),
                      "times": st.get("play_times",
                                      len(st.get("play_keys", [])))}]
        for i, spec in enumerate(specs):
            if d["player"] != spec.get("player", 0):
                continue
            if len(played) <= i:
                played.extend([[] for _ in range(i - len(played) + 1)])
            if len(played[i]) >= spec.get("times", len(spec.get("keys", []))):
                continue
            hit = [key for key in spec.get("keys", []) if key in keys]
            if hit:
                played[i].append(hit[0])
                e.answer([keys.index(hit[0])])
                return
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer([])
    elif k == "pay_mana":
        e.answer([0])
    elif k == "yes_no":
        st["yes_no_seen"] = st.get("yes_no_seen", 0) + 1
        e.answer([keys.index("yes")])
    elif k == "choose_cards":
        if st.get("choose_max"):
            e.answer(list(range(d.get("max", d.get("min", 1)))))
        else:
            e.answer(list(range(d.get("min", 1))))
    elif k == "choose_replacement":
        want = st.get("replace_want")
        if want:
            hit = [key for key in keys if key.startswith(want)]
            if hit:
                e.answer([keys.index(hit[0])])
                return
        if "decline" in keys:
            e.answer([keys.index("decline")])
        else:
            e.answer([0])
    elif k == "attack" and st.get("attack_keys"):
        if st.get("attacked", 0) < len(st["attack_keys"]):
            want = st["attack_keys"][st.get("attacked", 0)]
            if want in keys:
                st["attacked"] = st.get("attacked", 0) + 1
                e.answer([keys.index(want)])
                return
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer([])
    elif k == "block":
        if "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer([0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    elif d.get("min", 0) == 0:
        e.answer([])
    else:
        e.answer(list(range(d["min"])))


def _drive(e, st, stop=None, record=None, maxn=800):
    for _ in range(maxn):
        if e.s.result is not None:
            return "result"
        if stop and stop(e):
            return "stop"
        d = e.advance()
        if d is None:
            return "done"
        if record is not None:
            record.append(d)
        _answer(e, d, st)
    raise AssertionError("drive did not settle")


# ---------- 形 ----------

def test_pilot914_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot914_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot914_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errs = list(v.iter_errors(copy.deepcopy(FORM_2016)))
    assert not errs, [str(e)[:200] for e in errs]


def test_pilot914_bad_mugen_climb_mod_rejected():
    bad = copy.deepcopy(FORM_2016)
    bad["abilities"][1]["mod"]["mugen_climb"] = {"tap": 3, "cost": 3}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORM_2016)
    bad2["abilities"][1]["mod"]["mugen_climb"] = {"tap": "3", "cost": 3,
                                                   "civs": ["darkness"]}
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


# ---------- 実挙動: 墓地へのムゲンクライム付与 ----------

def test_pilot914_granted_climb_from_graveyard(rules):
    """ゲンムが場にいれば、墓地の闇ドラゴンは付与された [dd03] で出られる。
    タップ3体＋闇3マナが支払われる。"""
    e = setup(rules, {"bz": ["T2016", "T2018", "T2019"],
                      "graveyard": ["T2017"],
                      "mana": ["T1994"] * 3, "shield": ["T001"]},
              {"shield": ["T001"]}, seed=914)
    st = {"play_keys": ["play:T2017:climb"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2017" in _defns(e_, "bz", 0))
    assert _defns(e, "bz", 0) == ["T2016", "T2017", "T2018", "T2019"]
    assert _defns(e, "graveyard", 0) == []
    assert _tapped_mana(e, 0) == 3
    assert _tapped_bz(e, 0) == 3


def test_pilot914_granted_climb_absent_without_source(rules):
    """ゲンムが場にいなければ、墓地のクリーチャーにクライムは付与されない。"""
    e = setup(rules, {"bz": ["T2018", "T2019", "T2020"],
                      "graveyard": ["T2017"],
                      "mana": ["T1994"] * 3, "shield": ["T001"]},
              {"shield": ["T001"]}, seed=914)
    st = {}
    _drive(e, st, stop=lambda e_: e_.s.turn == 2)
    assert _defns(e, "graveyard", 0) == ["T2017"]
    assert _tapped_mana(e, 0) == 0


def test_pilot914_granted_climb_not_from_hand(rules):
    """付与は墓地のクリーチャーだけ。手札の同じカードにクライム選択肢は出ない。"""
    e = setup(rules, {"bz": ["T2016", "T2018", "T2019"],
                      "hand": ["T2017"],
                      "mana": ["T1994"] * 3, "shield": ["T001"]},
              {"shield": ["T001"]}, seed=914)
    keys = [o["key"] for o in e._play_options(0)]
    assert "play:T2017" in keys
    assert "play:T2017:climb" not in keys


def test_pilot914_printed_climb_still_works(rules):
    """印刷のムゲンクライム [dd04] は従来どおり墓地から使える。出た時の
    may で山札の上8枚が墓地へ（20→12）。タップ4体＋闇4マナが支払われる。"""
    e = setup(rules, {"bz": ["T2018", "T2019", "T2020", "T2017"],
                      "graveyard": ["T2016"],
                      "mana": ["T1994"] * 4, "shield": ["T001"]},
              {"shield": ["T001"]}, seed=914)
    st = {"play_keys": ["play:T2016:climb"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2016" in _defns(e_, "bz", 0)
           and len(e_.zlist("deck", 0)) == 12)
    assert _defns(e, "bz", 0) == ["T2016", "T2017", "T2018", "T2019",
                                  "T2020"]
    assert "T2016" not in _defns(e, "graveyard", 0)
    assert len(e.zlist("deck", 0)) == 12
    assert _tapped_mana(e, 0) == 4
    assert _tapped_bz(e, 0) == 4


# ---------- 実挙動: 闇ドラゴンへのセイバー付与 ----------

def test_pilot914_saver_fires(rules):
    """ゲンムが場にいれば、闇ドラゴンの破壊時にセイバー置換が諮られ、
    選んだ身代わりがかわりに破壊される。T2017 は場に残る。"""
    e = setup(rules, {"bz": ["T2016", "T2017", "T2018"],
                      "shield": ["T001"]},
              {"bz": ["T2020"], "shield": ["T001"]}, seed=914)
    st = {"attack_keys": ["attack:T2017:player", "attack:T2020:T2017"],
          "replace_want": "replace:T2018:"}
    _drive(e, st, stop=lambda e_: "T2018" in _defns(e_, "graveyard", 0)
           and "T2017" in _defns(e_, "bz", 0))
    assert _defns(e, "bz", 0) == ["T2016", "T2017"]
    assert _defns(e, "graveyard", 0) == ["T2018"]


def test_pilot914_saver_declined(rules):
    """セイバーを断れば、闇ドラゴンは通常どおり破壊される。"""
    e = setup(rules, {"bz": ["T2016", "T2017", "T2018"],
                      "shield": ["T001"]},
              {"bz": ["T2020"], "shield": ["T001"]}, seed=914)
    st = {"attack_keys": ["attack:T2017:player", "attack:T2020:T2017"]}
    _drive(e, st, stop=lambda e_: "T2017" in _defns(e_, "graveyard", 0))
    assert _defns(e, "graveyard", 0) == ["T2017"]
    assert _defns(e, "bz", 0) == ["T2016", "T2018"]


def test_pilot914_saver_only_darkness_dragons(rules):
    """火のドラゴンの破壊時にセイバーは諮られない（置換決定が出ない）。"""
    e = setup(rules, {"bz": ["T2016", "T2019", "T2018"],
                      "shield": ["T001"]},
              {"bz": ["T2020"], "shield": ["T001"]}, seed=914)
    st = {"attack_keys": ["attack:T2019:player", "attack:T2020:T2019"]}
    record = []
    _drive(e, st, stop=lambda e_: "T2019" in _defns(e_, "graveyard", 0),
           record=record)
    assert _defns(e, "graveyard", 0) == ["T2019"]
    assert _defns(e, "bz", 0) == ["T2016", "T2018"]
    assert not [d for d in record if d["kind"] == "choose_replacement"]
