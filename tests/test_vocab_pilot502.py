"""語彙パイロット第502弾:
attack_flash_summon（相手のクリーチャーが
攻撃する時、手札からクリーチャーを出す、
pure 2件全件）— ドリフト（attack 誘発＋
手札ゾーン誘発＋move reason: put＋第186弾
battle_substitute＋battle_power）。

gap 名 attack_flash_summon と partial の注記
「攻撃時に手札から出す処理を表す語彙が無い」
は古い記録で、部品はすべて確立済みだった:

- アラシ・タイガーの「相手のクリーチャーが
  攻撃する時、光のエンジェル・コマンドを
  １体、自分の手札から出す」は、発生源が
  バトルゾーンにある通常の attack 誘発＋
  may [move {select: {zone: hand, …},
  to: bz, reason: put}]（「出す」は召喚では
  ないため play_free〔召喚したことになる〕
  ではなく move reason: put の確立形。
  submit の警告で確認）。
  第1条項「このクリーチャーまたは自分の他の
  エンジェル・コマンドを出した時、山札の
  上から1枚目をシールド化してもよい」は
  move 誘発（subject は race_has フィルタ、
  self を含む）＋ may [move {from_top: 1,
  to: shield, reason: charge}]（シールド化の
  確立形。dm33-s01 の登録形と同型）。
- バトライオウDXの「相手のクリーチャーが
  自分の火のドラゴンを攻撃する時〜この
  クリーチャーを手札から出してもよい」は
  手札ゾーン誘発 {zone: hand, when:
  {event: attack, subject: {owner: opp},
  target: {owner: you, filter: {civs: [fire],
  race_has: ドラゴン}}}}（when の target
  照合は defs／events の確立基盤）＋
  if {not: {exists: {zone: bz, owner: you,
  filter: {name: 熱血逆転 バトライオウDX}}}}
  （「バトルゾーンに1体もなければ」）＋
  may [move {select: {ref: self}, to: bz,
  reason: put}]。
- 「自分の他の火のクリーチャーがバトルする
  時、かわりにこのクリーチャーにバトルさせて
  もよい」は第186弾の replace {when:
  {event: battle, subject: {owner: you,
  filter: {types: [creature], civs: [fire]},
  other: true}}, instead: [battle_substitute]}
  （タップを伴わない形）。「バトル中+5000」は
  static {affects: self, mod: {battle_power:
  {amount: 5000}}}（第496弾タイマンの確立形）。

対象は pure 2件全件:
- dmx12a-s01 真実の名 アラシ・タイガー
  （光 / コスト10 / パワー12000 /
  エンジェル・コマンド, アンノウン、
  proto T1363 型、alias 無し）
- dmx22a-015 熱血逆転 バトライオウDX
  （火 / コスト7 / パワー8000 /
  ガイアール・コマンド・ドラゴン、
  proto T1364 型、alias promoy13-029 は
  独立した rejects 行なし）
対象・alias とも real.yaml /
real_akashic.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml / converted.yaml
のいずれにも未登録（選定段階で実測。
canon は両件とも自身と一致することも
確認済み）。

センサス（rejects 1,771件）: pure 1,625件 /
multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の
作法）。
"""
import copy
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_rules, load_tables, parse_card  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

FORM_ARASHI = {
    "id": "dmx12a-s01", "name": "真実の名 アラシ・タイガー",
    "types": ["creature"], "civs": ["light"],
    "cost": 10, "power": 12000,
    "races": ["エンジェル・コマンド", "アンノウン"],
    "mana": 1,
    "text": ("このクリーチャーまたは自分の他のエンジェル・コマンドをバトルゾーンに出した時、自分の山札の上から１枚目を裏向きのまま、新しいシールドとして自分のシールドゾーンに加えてもよい。\n"
             "相手のクリーチャーが攻撃する時、光のエンジェル・コマンドを１体、自分の手札からバトルゾーンに出してもよい。\n"
             "T・ブレイカー（このクリーチャーはシールドを３枚ブレイクする）"),
    "keywords": ["triple_breaker"],
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "race_has": "エンジェル・コマンド"}}},
         "effect": [
             {"op": "may", "body": [
                 {"op": "move",
                  "select": {"zone": "deck", "owner": "you",
                             "from_top": 1},
                  "to": "shield", "reason": "charge"}]}]},
        {"kind": "trigger",
         "when": {"event": "attack",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"]}}},
         "effect": [
             {"op": "may", "body": [
                 {"op": "move",
                  "select": {"zone": "hand", "owner": "you",
                             "filter": {"types": ["creature"],
                                        "civs": ["light"],
                                        "race_has": "エンジェル・コマンド"},
                             "count": 1},
                  "to": "bz", "reason": "put"}]}]}]}

FORM_BATORAIOU = {
    "id": "dmx22a-015", "name": "熱血逆転 バトライオウDX",
    "types": ["creature"], "civs": ["fire"],
    "cost": 7, "power": 8000,
    "races": ["ガイアール・コマンド・ドラゴン"],
    "mana": 1,
    "text": ("相手のクリーチャーが自分の火のドラゴンを攻撃する時、自分の《熱血逆転 バトライオウDX》がバトルゾーンに１体もなければ、このクリーチャーを自分の手札からバトルゾーンに出してもよい。W・ブレイカー自分の他の火のクリーチャーが相手のクリーチャーとバトルする時、かわりにこのクリーチャーにバトルさせてもよい。バトル中、このクリーチャーのパワーを+5000する。"),
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "trigger", "zone": "hand",
         "when": {"event": "attack",
                  "subject": {"owner": "opp",
                              "filter": {"types": ["creature"]}},
                  "target": {"owner": "you",
                             "filter": {"types": ["creature"],
                                        "civs": ["fire"],
                                        "race_has": "ドラゴン"}}},
         "if": {"not": {"exists": {"zone": "bz", "owner": "you",
                                   "filter": {"name": "熱血逆転 バトライオウDX"}}}},
         "effect": [
             {"op": "may", "body": [
                 {"op": "move",
                  "select": {"ref": "self"},
                  "to": "bz", "reason": "put"}]}]},
        {"kind": "replace",
         "when": {"event": "battle",
                  "subject": {"owner": "you",
                              "filter": {"types": ["creature"],
                                         "civs": ["fire"]},
                              "other": True}},
         "instead": [{"op": "battle_substitute"}]},
        {"kind": "static", "affects": "self",
         "mod": {"battle_power": {"amount": 5000}}}]}

FORMS = {"dmx12a-s01": FORM_ARASHI, "dmx22a-015": FORM_BATORAIOU}
PROTO_OF = {"dmx12a-s01": "T1363", "dmx22a-015": "T1364"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _cid(e, player, defn, nth=0):
    return [c for c in e.zlist("bz", player)
            if e.s.cards[c].defn == defn
            and e.s.cards[c].controller == player][nth]


def _tap(e, player, defn):
    e.s.cards[_cid(e, player, defn)].tapped = True


def _drive(e, play=None, attack=None, attack_target=None,
           choose_pref=None, stop=None, limit=2500):
    """play でカードを出し、attack（defn）で
    attack_target（defn。省略時はプレイヤー）を
    攻撃するまで進める汎用ドライバ。"""
    state = {"seen": []}
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        if stop and stop(e):
            return state
        state["seen"].append(d["kind"])
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        atk_key = f"attack:{attack}:{attack_target}" if attack_target \
            else f"attack:{attack}:player"
        if play and not state.get("played") and kind == "main" \
                and f"play:{play}" in keys:
            e.answer([keys.index(f"play:{play}")])
            state["played"] = True
        elif attack and not state.get("attacked") \
                and kind == "attack" and atk_key in keys:
            e.answer([keys.index(atk_key)])
            state["attacked"] = True
        elif kind in ("choose_cards", "order"):
            idxs = list(range(len(keys)))
            if choose_pref:
                rank = {n: i for i, n in enumerate(choose_pref)}
                idxs.sort(key=lambda i: rank.get(
                    e.s.cards[d["options"][i]["cid"]].defn, 99))
            n = d.get("max", d.get("min", 0))
            e.answer(sorted(idxs[:n]))
        elif kind == "choose_replacement":
            sub = [k for k in keys if k.startswith("battle_sub:")]
            e.answer([keys.index(sub[0])] if sub
                     else [keys.index("decline")])
            state["substituted"] = True
        elif "yes" in keys:
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop and stop(e):
            return state
    raise AssertionError("limit reached")


def _shields(e, player):
    return len(e.zlist("shield", player))


def _in_bz(e, player, defn):
    return any(e.s.cards[c].defn == defn for c in e.zlist("bz", player))


def _in_hand(e, player, defn):
    return any(e.s.cards[c].defn == defn
               for c in e.zlist("hand", player))


# ---------- parse / validation ----------

def test_pilot502_proto_parse(rules):
    for tid, form in FORMS.items():
        c = proto_card(PROTO_OF[tid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "keywords",
                  "abilities"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[tid], k)
        d = rules.cards[PROTO_OF[tid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot502_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot502_invalid_forms():
    bad = copy.deepcopy(FORM_BATORAIOU)
    bad["abilities"][0]["when"]["target"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_BATORAIOU)
    bad["abilities"][1]["instead"][0]["tap"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot502_arashi_puts_shield_when_angel_command_enters(rules):
    """アラシ型: 自分のエンジェル・コマンド
    （2体目の T1363）を出すと、山札の上から
    1枚目が新しいシールドに加わる。"""
    e = _build(rules,
               {"hand": ["T1363"], "mana": ["T004"] * 10,
                "bz": ["T1363"], "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    before = _shields(e, 0)
    st = _drive(e, play="T1363",
                stop=lambda e: _shields(e, 0) > before)
    assert st.get("played")
    assert _shields(e, 0) == before + 1


def test_pilot502_arashi_flash_summon_on_opponent_attack(rules):
    """アラシ型: 相手クリーチャーが攻撃する時、
    手札の光のエンジェル・コマンド（T1363）を
    バトルゾーンに出せる（攻撃はそのまま
    シールドを割る）。"""
    e = _build(rules,
               {"bz": ["T005"], "deck": ["T001"] * 15},
               {"bz": ["T1363"], "hand": ["T1363"],
                "deck": ["T001"] * 15})
    before = _shields(e, 1)
    st = _drive(e, attack="T005",
                stop=lambda e: e.s.active == 1)
    assert st.get("attacked")
    assert sum(1 for c in e.zlist("bz", 1)
               if e.s.cards[c].defn == "T1363") == 2
    # シールドは相殺: 出た T1363 に対して在場・新規の
    # 2体のアラシ型の第1条項がそれぞれ1枚シールド化し、
    # T005 の W・ブレイカーで2枚割れる
    assert _shields(e, 1) == before


def test_pilot502_batoraio_flash_summon_when_dragon_attacked(rules):
    """バトライオウ型: 相手クリーチャーが自分の
    火のドラゴン（T329）を攻撃する時、バトル
    ゾーンに同名がいなければ、手札のこの
    クリーチャーを出せる。"""
    e = _build(rules,
               {"bz": ["T005"], "deck": ["T001"] * 15},
               {"bz": ["T329"], "hand": ["T1364"],
                "deck": ["T001"] * 15})
    _tap(e, 1, "T329")
    st = _drive(e, attack="T005", attack_target="T329",
                stop=lambda e: _in_bz(e, 1, "T1364"))
    assert st.get("attacked")
    assert _in_bz(e, 1, "T1364")
    assert not _in_hand(e, 1, "T1364")


def test_pilot502_batoraio_no_flash_summon_when_copy_in_bz(rules):
    """バトライオウ型: バトルゾーンに同名が
    1体いれば、手札の2体目は出ない。"""
    e = _build(rules,
               {"bz": ["T005"], "deck": ["T001"] * 15},
               {"bz": ["T329", "T1364"], "hand": ["T1364"],
                "deck": ["T001"] * 15})
    _tap(e, 1, "T329")
    before = _shields(e, 0)
    st = _drive(e, attack="T005", attack_target="T329",
                stop=lambda e: e.s.active == 1
                or _shields(e, 0) != before)
    assert st.get("attacked")
    assert _in_hand(e, 1, "T1364")


def test_pilot502_batoraio_battle_substitute_with_battle_power(rules):
    """バトライオウ型: 自分の他の火の
    クリーチャー（T329）が T1363（12000）に
    攻撃された時、かわりにバトライオウが
    バトルし、バトル中+5000（8000→13000）で
    勝つ。+5000 が無ければ負ける相手で検証。"""
    e = _build(rules,
               {"bz": ["T1363"], "deck": ["T001"] * 15},
               {"bz": ["T1364", "T329"], "deck": ["T001"] * 15})
    _tap(e, 1, "T329")
    atk = _cid(e, 0, "T1363")
    bat = _cid(e, 1, "T1364")
    other = _cid(e, 1, "T329")
    st = _drive(e, attack="T1363", attack_target="T329",
                stop=lambda e: e.s.active == 1)
    assert st.get("attacked") and st.get("substituted")
    assert e.s.cards[atk].zone == "graveyard"
    assert e.s.cards[bat].zone == "bz"
    assert e.s.cards[other].zone == "bz"
