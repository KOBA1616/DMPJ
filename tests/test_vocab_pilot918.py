# -*- coding: utf-8 -*-
"""第918弾: discard_replacement_summon — DRIFT（新規語彙なし）
（dm24ex3-rp1s08「グラディアン・バレット・ドラゴン」）。

選定（rejects 602件を再センサス。統合ブランチ、HEAD d0d83172 基点）:
- 大半は範囲外: gr_summon 150、hyperdimensional_zone 113、aura 109、
  dragheart 45、hyperdimensional_summon 43、psychic_filter 28、out_of_game 23、
  duelist_link 20、outside_game 12、pandora_shift 4、
  reversal_strike_hyperdimensional 3、dragheart_equip 2、
  hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、psychic_chance 1、
  aura_filter 1、outside_game_pack 1、outside_game_music 1、
  dragheart_from_hyperspatial 1。
  pure-1行589件、多重12件、gap空1件（dmex17-032、ドラグハート装備で範囲外）。
- 却下継続（再測定済み）: wd_field（第301・316・318・320弾で評価済み却下。
  場ゾーン新設級で各カード固有の機構。第917弾の docstring も同じ結論）、
  king_cell (2、評価済み却下）、look_replacement (1、look/reveal のイベント化
  は深いエンジン手術のため見送り）、master_j_tornado (2)／master_gods (1、
  GR召喚条項を含むため範囲外）、multicolor_mana_buso (1)／super_s_back (1、
  ドラグハート条項を含むため範囲外）、enters_replacement (1、超次元条項を含む
  ため範囲外）、soul_evolution (1、並行する第913弾エージェントが実施中）、
  copy_abilities (1、dmr03-008。「q」能力の文面が欠落しており正確に表せない）、
  extra_turn_restriction (1、公式文に ??? がありデータ不完全）、double_power
  (1、テキスト書き換え条項が表せない）、ore_evolution (1、物理ギミック＋年齢
  依存で表せない）、puzzle (1、実世界のパズル要素）、
  real_world_weather_condition (1、実世界の気象情報に依存）、forbidden (1、
  封印＋裏返しの大機構で1弾では重すぎる）、venue_reference (2、text・partial
  なしでデータ無し）、battle_power_external_count (1、実世界の登録者数に依存）、
  win_replacement_grandchild (1、実世界の孫に依存）、janken_streak_count／
  janken_win_hand_event／janken_text_filter (3、じゃんけんは実世界ミニゲーム。
  うち2件は text なし）、sst_as_if_no_shield (1、text なし）、
  holy_field_grant_unspecified (1、与える能力が文面で特定できない）、
  opponent_chooses_unused_mode (1、選択肢に GR召喚・サイキック条項を含むため
  範囲外）、ninja_k (1、跳次元召喚条項を含むため範囲外）、
  jigoku_henrei (1、dm36-005。「その能力を使った時」の誘発に能力使用イベント
  が無く、別途の設計判断が要るため見送り）、ddd_conditional_grant (1、
  dm25ex3-rp4dm1。DDD の条件付き付与＋攻撃中クリーチャーのコストによる動的軽減。
  declared_cost_reduce は固定量のみで、攻撃中クリーチャーのコスト参照は新しい
  式評価が要るため見送り）、activate_when_can_attack (1、dmc60-011。「攻撃
  できる時」の誘発タイミング＋攻撃対象の拡張＋プレイヤー攻撃禁止の3点で、
  攻撃宣言まわりの設計判断が要るため見送り）、
  distinct_soul_count_condition (1、dm25ex3-rp4006。ソウル数えは並行913弾の
  ソウル語彙に依存するため、913 の着地待ちで見送り）、wondouble (1、
  dmex18-051。面の名前が x／y の仮置きでデータ不完全）、dm23ex3-005（多重2:
  first_time_be_chosen_protection＋mana_treat_as_all_civs。どちらも新しい条件
  付き機構で深い）、dmex08-267（多重2: janken_loss_replace＋
  battle_outcome_replace。text・partial なし）、dmx15-002（多重2:
  g_link_360＋name_addition。ゴッド・リンクの大機構）、dm26ex4-015／
  dmrp12-024／dmr01-007／dm25ex2-054／dm25ex4-034／dm23ex2-cho006／
  dm25ex4-tr10／dm25ex4-019／dm25ex2-057（多重。超次元・サイキック・オーラ
  条項で範囲外）。
- 選定: dm24ex3-rp1s08「グラディアン・バレット・ドラゴン」（pure 1、gap
  discard_replacement_summon）。main 8c966c32 の converted に無く、main
  rejects に同ギャップで1行あり、重なりなし。alias 候補 dm24ex3-rp1tr06／
  dm24rp1-s08／dm24rp1-tr06（提出前に照合すること）。

設計（ドリフト — 新規語彙なし、エンジン変更なし）:
- 攻撃時誘発（手札を1枚捨て、カードを1枚引く）は partial 銀行済み as-is。
- 置換の形: {kind: replace, optional: true, when: {event: move, from: hand,
  to: graveyard, reason: discard, subject: {owner: you, other: true,
  filter: {types: [creature], cost_le: 3}}}}。手札→墓地・理由 discard の置換は
  dmex09-029／dm26ex3-dcr006（自己）、他カード発生源は dmrp04s-005、
  once_per_turn 付き他カード置換は dm26ex1-n008。
- 束単位の各ターン一度: once_per_turn は使わない。ev_task は束のカードごとに
  置換を諮り、once_per_turn の印は選択時に立つため、同時捨ての2枚目は諮問で
  弾かれる（対照テスト test_pilot918_once_per_turn_replaces_only_first で実測）。
  公式文の「１体以上...それらを...すべて」は束単位の置換なので、代わりに if
  {not: {self_marked: guardian_bullet_discard}}＋instead 末尾の {op: mark,
  name: guardian_bullet_discard, of_self: true} を使う（c47-sec002 の印パターン）。
  instead は諮問パスが終わってから束で走るため、同束の全カードは印が立つ前に
  諮問を通過する（全て置換される）。別アクションの捨てでは印が立っているため
  置換されない。印は turn スコープで次ターンに消える。
- instead: move {ref: event.subject} → bz（as: summoned で移動後参照を束縛。
  第915弾の as 束縛。400.8 で移動前参照は死ぬため event.subject のままでは
  modify が届かない）＋modify {ref: summoned} grant [speed_attacker]
  duration end_of_turn（dmex10-005 の形）。
- 既知の隅: 混合回答（同束の1枚目を断り2枚目を受ける）はエンジンのカードごと
  諮問では防げない。公式は束単位の1回の判断だが、現行の諮問はカードごと。
  受諾／拒否を統一すれば公式どおり。束単位の諮問は別途のエンジン変更が要るため
  本弾では範囲外として記録する。
- **実測した設計変更（instead 内の modify は働かない）**: instead 内の move
  は capture され、instead が終わってから束と同時に適用される（609.9。
  events.py の h_capture／h_event_task）。そのため move の `as:` 束縛は
  instead の中では空になり（h_bind がゾーン照合で空リストを入れる。
  第301〜312弾の教訓「instead 内の move の as は空」と同じ）、modify
  {ref: summoned} は対象0件の空振りになる（実測: T2043 は bz に出て印も立つ
  が keywords は空）。ce の affected は [cid, gen] の完全一致のため、
  move 前の event.subject で modify しても移動後の gen+1 には届かない。
  そこで付与は置換後の誘発に分離する: trigger {event: move, to: bz,
  reason: put, subject: {owner: you, other: true, filter: {types:
  [creature], cost_le: 3}}, cause: {defn: <このカード>}} ＋ effect modify
  {ref: event.subject} grant [speed_attacker] duration end_of_turn。
  移動の適用レコードは subject が移動後の参照・cause_defn が発生源の defn
  になる（_apply_one）。cause による照合は基盤B1の確立語彙で、dmx25-l01 が
  cause {defn: <自カード>} の先例。move 誘発＋modify event.subject は
  dm26rp2-018／dm24ex3-rp4tr5 の確立形。cause で絞るため、同じターンに
  別効果で出したコスト3以下クリーチャーには付かない（reason put だけでは
  他の put 効果と区別できないため、cause が要る）。置換の instead は move
  ＋mark のみになる。

結論（ドリフト）:
- proto T2042（dm24ex3-rp1s08 形）/T2043（コスト3クリーチャー）/T2044
  （コスト4クリーチャー）/T2045（捨てられ呪文）/T2046（コスト2クリーチャー）
  /T2047（2枚捨て呪文）/T2048（1枚捨て呪文）/T2049（once_per_turn 対照形）。
  次の番号: パイロット919／プロト T2050。
- テスト駆動の罠: (1) 候補1枚の choose、支払い組み合わせ1通りの pay_mana は
  決定として現れないため、最終状態で assert すること。(2) 捨てるカードの選択は
  choose_cards の option key（"hand:<defn>:<tapped>"）で defn を指定して答える
  こと。手札の並びに依存する添字答えはしない。同じ defn が2枚ある時の1枚選び
  は先頭1件だけ答えること（全件答えると max を超えて IllegalAnswer になる）。
  (3) choose_replacement の option key は "replace:<defn>:<置換能力の添字>"
  （読み込み後の能力一覧での位置。キーワード展開でずれるため本形は 3）。
  (4) 付与は置換後の誘発で解決されるため、停止条件は bz＋印だけでなく付与
  まで含めること（bz＋印だけでは誘発の解決前に止まってしまう）。(5) ターン1
  にドローはない。
- instead 内の move は capture され、as は空になる。instead の中で移動後
  のカードへ modify する形は書けない（第301〜312弾の教訓と同じ）。付与は
  置換後の誘発（cause defn 照合）へ分離すること。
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

TEXT_918 = ("スピードアタッカー\nW・ブレイカー\n"
            "このクリーチャーが攻撃する時、自分の手札を１枚捨て、カードを１枚引く。\n"
            "各ターンに一度、コスト３以下のクリーチャーを１体以上自分の手札から捨てる時、"
            "それらを墓地に置くかわりにすべて出してもよい。このターン、それらに「スピードアタッカー」を与える。")


def _attack_918():
    return {
        "kind": "trigger", "when": {"event": "attack", "subject": "self"},
        "effect": [{"op": "discard",
                    "select": {"zone": "hand", "owner": "you", "count": 1}},
                   {"op": "draw", "count": 1}],
    }


def _replace_918():
    return {
        "kind": "replace", "optional": True,
        "when": {"event": "move", "from": "hand", "to": "graveyard",
                 "reason": "discard",
                 "subject": {"owner": "you", "other": True,
                             "filter": {"types": ["creature"], "cost_le": 3}}},
        "if": {"not": {"self_marked": "guardian_bullet_discard"}},
        "instead": [
            {"op": "move", "select": {"ref": "event.subject"},
             "to": "bz", "reason": "put"},
            {"op": "mark", "name": "guardian_bullet_discard", "of_self": True},
        ],
    }


def _grant_trigger(defn):
    """置換で出したクリーチャーにスピードアタッカーを与える誘発。
    instead 内の modify は働かない（move が capture され as が空になる）
    ため、移動後の誘発で cause defn を照合して付与する。
    defn は発生源自身の id（proto 形は T2042／T2049、登録形は実カード id）。"""
    return {
        "kind": "trigger",
        "when": {"event": "move", "to": "bz", "reason": "put",
                 "subject": {"owner": "you", "other": True,
                             "filter": {"types": ["creature"], "cost_le": 3}},
                 "cause": {"defn": defn}},
        "effect": [{"op": "modify", "select": {"ref": "event.subject"},
                    "mod": {"grant": ["speed_attacker"]},
                    "duration": "end_of_turn"}],
    }


def _replace_once_per_turn():
    """対照形: once_per_turn を使うと同時捨ての2枚目が置換されない。"""
    form = _replace_918()
    form["once_per_turn"] = True
    del form["if"]
    form["instead"] = form["instead"][:1]
    return form


def _form_2042():
    return {
        "id": "T2042", "name": "グラディアン・バレット・ドラゴン",
        "types": ["creature"], "civs": ["fire"],
        "cost": 5, "mana": 1, "power": 7000, "races": ["アーマード・ドラゴン"],
        "keywords": ["speed_attacker", "double_breaker"],
        "text": TEXT_918,
        "abilities": [_attack_918(), _replace_918(), _grant_trigger("T2042")],
    }


def _form_2049():
    form = _form_2042()
    form["id"] = "T2049"
    form["name"] = "試験・各ターン一度置換型"
    form["abilities"][1] = _replace_once_per_turn()
    form["abilities"][2] = _grant_trigger("T2049")
    return form


FORMS = {
    "T2042": _form_2042(),
    "T2043": {"id": "T2043", "name": "試験・コスト3クリーチャー",
              "types": ["creature"], "civs": ["fire"], "cost": 3, "mana": 1,
              "power": 3000, "races": ["ヒューマノイド"], "text": ""},
    "T2044": {"id": "T2044", "name": "試験・コスト4クリーチャー",
              "types": ["creature"], "civs": ["fire"], "cost": 4, "mana": 1,
              "power": 4000, "races": ["ヒューマノイド"], "text": ""},
    "T2045": {"id": "T2045", "name": "試験・捨てられ呪文",
              "types": ["spell"], "civs": ["fire"], "cost": 2, "mana": 1,
              "text": "", "spell": [{"op": "draw", "count": 1}]},
    "T2046": {"id": "T2046", "name": "試験・コスト2クリーチャー",
              "types": ["creature"], "civs": ["fire"], "cost": 2, "mana": 1,
              "power": 2000, "races": ["ヒューマノイド"], "text": ""},
    "T2047": {"id": "T2047", "name": "試験・2枚捨て呪文",
              "types": ["spell"], "civs": ["fire"], "cost": 1, "mana": 1,
              "text": "",
              "spell": [{"op": "discard",
                         "select": {"zone": "hand", "owner": "you", "count": 2}}]},
    "T2048": {"id": "T2048", "name": "試験・1枚捨て呪文",
              "types": ["spell"], "civs": ["fire"], "cost": 1, "mana": 1,
              "text": "",
              "spell": [{"op": "discard",
                         "select": {"zone": "hand", "owner": "you", "count": 1}}]},
    "T2049": _form_2049(),
}


def _defns(e, zone, p):
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _cid(e, zone, p, defn):
    for c in e.zlist(zone, p):
        if e.s.cards[c].defn == defn:
            return c
    raise AssertionError(f"{defn} not in {zone} of {p}")


def _marked(e):
    """置換の印が立っているか（turn スコープ、発生源インスタンス単位）。"""
    return any(k.startswith("guardian_bullet_discard:")
               for k in e.s.turn_counters)


def _granted(e, did):
    """置換で出したクリーチャーにスピードアタッカーが付与されたか。"""
    if did not in _defns(e, "bz", 0):
        return False
    return "speed_attacker" in e.chars(_cid(e, "bz", 0, did))["keywords"]


def _opt_defn(o):
    parts = (o.get("key") or "").split(":")
    return parts[1] if len(parts) > 1 else None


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
        wants = st.get("yes_no") or ["yes"]
        i = st.get("yes_no_i", 0)
        st["yes_no_i"] = i + 1
        want = wants[i] if i < len(wants) else "yes"
        e.answer([keys.index(want)])
    elif k == "choose_cards":
        wants = st.get("choose_wants")
        if wants is not None:
            i = st.get("choose_wants_i", 0)
            st["choose_wants_i"] = i + 1
            want = wants[i] if i < len(wants) else None
            if want is not None:
                if isinstance(want, str):
                    # 1枚選び: 同じ defn が複数ある時は先頭1件だけ答える
                    # （全件答えると max を超えて IllegalAnswer になる）
                    idxs = [j for j, o in enumerate(d["options"])
                            if _opt_defn(o) == want][:1]
                else:
                    idxs = [j for j, o in enumerate(d["options"])
                            if _opt_defn(o) in want]
                e.answer(idxs)
                return
        if st.get("choose_max"):
            e.answer(list(range(d.get("max", d.get("min", 1)))))
        else:
            e.answer(list(range(d.get("min", 1))))
    elif k == "order_cards":
        want = st.get("order_want")
        if want is not None:
            e.answer(list(want))
        else:
            e.answer(list(range(d.get("min", len(keys)))))
    elif k == "choose_replacement":
        wants = st.get("replace_wants")
        if wants is not None:
            i = st.get("replace_wants_i", 0)
            st["replace_wants_i"] = i + 1
            want = wants[i] if i < len(wants) else None
        else:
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
        if e.s.turn < st.get("attack_from_turn", 1):
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer([])
        elif st.get("attacked", 0) < len(st["attack_keys"]):
            want = st["attack_keys"][st.get("attacked", 0)]
            if want in keys:
                st["attacked"] = st.get("attacked", 0) + 1
                e.answer([keys.index(want)])
                return
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer([])
        elif "pass" in keys:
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

def test_pilot918_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot918_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot918_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data" / "schema" / "card.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in FORMS.values():
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot918_bad_forms_rejected():
    bad = copy.deepcopy(FORMS["T2042"])
    bad["abilities"][1]["when"]["event"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad2 = copy.deepcopy(FORMS["T2042"])
    bad2["abilities"][1]["if"] = {"not": {"self_marked": 123}}
    with pytest.raises(DefError):
        parse_card(bad2, TABLES)


# ---------- 実挙動: 捨て置換 ----------

def _setup_918(rules, p0, seed=918):
    return setup(rules, p0, {"shield": ["T001"]}, seed=seed)


def test_replace_single_discard(rules):
    """コスト3クリーチャーを1枚捨てると、置換でバトルゾーンに出る。
    スピードアタッカーがこのターン付与され、印が立つ。墓地には行かない。"""
    e = _setup_918(rules, {"bz": ["T2042"], "hand": ["T2048", "T2043"],
                            "mana": ["T1659"], "shield": ["T001"]})
    st = {"play_keys": ["play:T2048"], "play_times": 1,
          "replace_want": "replace:T2042"}
    # 停止条件に付与を含める: 付与は置換後の誘発で解決されるため、bz＋印だけでは
    # 誘発の解決前に止まってしまう。
    _drive(e, st, stop=lambda e_: _granted(e_, "T2043") and _marked(e_))
    cid = _cid(e, "bz", 0, "T2043")
    assert "speed_attacker" in e.chars(cid)["keywords"]
    assert "T2043" not in _defns(e, "graveyard", 0)
    assert _marked(e)


def test_replace_decline_then_reuse(rules):
    """断れば墓地に行き、印は立たない。同じターンの次の捨てでは置換が
    再び諮られ、受ければバトルゾーンに出る。"""
    e = _setup_918(rules, {"bz": ["T2042"],
                            "hand": ["T2048", "T2048", "T2043", "T2046"],
                            "mana": ["T1659", "T1659"], "shield": ["T001"]})
    st = {"play_keys": ["play:T2048"], "play_times": 2,
          "choose_wants": ["T2043", "T2046"],
          "replace_wants": [None, "replace:T2042"]}
    _drive(e, st, stop=lambda e_: _granted(e_, "T2046") and _marked(e_))
    assert "T2043" in _defns(e, "graveyard", 0)
    cid = _cid(e, "bz", 0, "T2046")
    assert "speed_attacker" in e.chars(cid)["keywords"]
    assert _marked(e)


def test_replace_multi_discard_both(rules):
    """コスト3以下のクリーチャーを2枚同時に捨てると、両方とも置換で出る
    （束単位の各ターン一度）。両方にスピードアタッカーが付く。"""
    e = _setup_918(rules, {"bz": ["T2042"],
                            "hand": ["T2047", "T2043", "T2046"],
                            "mana": ["T1659"], "shield": ["T001"]})
    st = {"play_keys": ["play:T2047"], "play_times": 1,
          "choose_wants": [["T2043", "T2046"]],
          "replace_want": "replace:T2042"}
    _drive(e, st, stop=lambda e_: _granted(e_, "T2043")
           and _granted(e_, "T2046") and _marked(e_))
    for did in ("T2043", "T2046"):
        cid = _cid(e, "bz", 0, did)
        assert "speed_attacker" in e.chars(cid)["keywords"]
    assert "T2043" not in _defns(e, "graveyard", 0)
    assert "T2046" not in _defns(e, "graveyard", 0)


def test_replace_once_per_turn(rules):
    """同じターンに2回捨てると、2回目は置換されない（印が立っている）。
    choose_replacement の決定は1回だけ出る。"""
    e = _setup_918(rules, {"bz": ["T2042"],
                            "hand": ["T2048", "T2048", "T2043", "T2046"],
                            "mana": ["T1659", "T1659"], "shield": ["T001"]})
    st = {"play_keys": ["play:T2048"], "play_times": 2,
          "choose_wants": ["T2043", "T2046"],
          "replace_want": "replace:T2042"}
    rec = []
    _drive(e, st, record=rec,
           stop=lambda e_: "T2046" in _defns(e_, "graveyard", 0))
    assert "T2043" in _defns(e, "bz", 0)
    assert "T2046" in _defns(e, "graveyard", 0)
    assert sum(1 for d in rec if d["kind"] == "choose_replacement") == 1


def test_replace_next_turn_available(rules):
    """次の自分のターンには印が消えており、置換が再び使える。"""
    e = _setup_918(rules, {"bz": ["T2042"],
                            "hand": ["T2048", "T2048", "T2043", "T2046",
                                     "T2046"],
                            "mana": ["T1659", "T1659"], "shield": ["T001"]})
    st = {"play_keys": ["play:T2048"], "play_times": 2,
          "choose_wants": ["T2043", "T2046"],
          "replace_want": "replace:T2042",
          "attack_keys": ["attack:T2042:player"], "attack_from_turn": 3}
    _drive(e, st, stop=lambda e_: e_.s.turn >= 2)
    assert not _marked(e)
    _drive(e, st, stop=lambda e_: _granted(e_, "T2046")
           and e_.s.turn >= 3)
    assert "T2043" in _defns(e, "bz", 0)
    assert _defns(e, "graveyard", 0).count("T2046") == 1
    cid = _cid(e, "bz", 0, "T2046")
    assert "speed_attacker" in e.chars(cid)["keywords"]
    assert _marked(e)


def test_no_replace_cost4(rules):
    """コスト4のクリーチャーを捨てても置換は諮られない。墓地に行く。"""
    e = _setup_918(rules, {"bz": ["T2042"], "hand": ["T2048", "T2044"],
                            "mana": ["T1659"], "shield": ["T001"]})
    st = {"play_keys": ["play:T2048"], "play_times": 1}
    rec = []
    _drive(e, st, record=rec,
           stop=lambda e_: "T2044" in _defns(e_, "graveyard", 0))
    assert not any(d["kind"] == "choose_replacement" for d in rec)
    assert not _marked(e)


def test_no_replace_spell(rules):
    """呪文を捨てても置換は諮られない。墓地に行く。"""
    e = _setup_918(rules, {"bz": ["T2042"], "hand": ["T2048", "T2045"],
                            "mana": ["T1659"], "shield": ["T001"]})
    st = {"play_keys": ["play:T2048"], "play_times": 1}
    rec = []
    _drive(e, st, record=rec,
           stop=lambda e_: "T2045" in _defns(e_, "graveyard", 0))
    assert not any(d["kind"] == "choose_replacement" for d in rec)
    assert not _marked(e)


def test_pilot918_once_per_turn_replaces_only_first(rules):
    """対照: once_per_turn を使うと、同時捨ての2枚目は置換されない。
    だから本形は印による束単位の制限を使う。"""
    e = _setup_918(rules, {"bz": ["T2049"],
                            "hand": ["T2047", "T2043", "T2046"],
                            "mana": ["T1659"], "shield": ["T001"]})
    st = {"play_keys": ["play:T2047"], "play_times": 1,
          "choose_wants": [["T2043", "T2046"]],
          "replace_want": "replace:T2049"}
    _drive(e, st, stop=lambda e_: "T2043" in _defns(e_, "bz", 0)
           and "T2046" in _defns(e_, "graveyard", 0))
    assert "T2043" in _defns(e, "bz", 0)
    assert "T2046" in _defns(e, "graveyard", 0)
    # 置換された1枚目には付与の誘発が働く（T2049 自身の cause で照合する）。
    assert _granted(e, "T2043")


# ---------- 実挙動: 攻撃時誘発との組合せ ----------

def test_attack_trigger_discards_and_replaces(rules):
    """ドラゴンの攻撃時誘発でコスト3クリーチャーを捨てると、置換で出る。
    捨てた後のドローも行われる（手札は捨てた分と引いた分で1枚）。"""
    e = _setup_918(rules, {"bz": ["T2042"], "hand": ["T2043"],
                            "mana": [], "shield": ["T001"]})
    st = {"attack_keys": ["attack:T2042:player"],
          "replace_want": "replace:T2042"}
    _drive(e, st, stop=lambda e_: _granted(e_, "T2043") and _marked(e_))
    cid = _cid(e, "bz", 0, "T2043")
    assert "speed_attacker" in e.chars(cid)["keywords"]
    assert len(_defns(e, "hand", 0)) == 1
