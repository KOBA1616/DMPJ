"""形式内機構の意味論修正（2026-12-15 第6弾）。

- 地獄返霊: 攻撃時だけでなく「その能力を使った時」（ability_use）にも誘発する
- リベルラ: 最初に使ったカードの効果でのみ選べない（2枚目以降は選べる）
- ランドヘッド: no_consecutive_turn（連続ターン禁止、no_extra_turn とは別）
- アバレチェーン if 形: 書き換え後も解決時再評価で2度目が効く
- replace_batch: 束全体で全か無か（断ったら再提示なし）、束トークンは一意
- after_move: 既にバトルゾーンにいる対象には現在の姿に付く（誤発動防止）
"""
import pytest
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import card_yaml_files

CARDS = """
cards:
  - id: XF01
    name: 試験ハンニバル改
    types: [creature]
    civs: [darkness]
    cost: 1
    power: 7000
    races: [テスト]
    mana: 1
    text: 地獄返霊4 / 出た時1枚引く。
    abilities:
    - kind: trigger
      when: {event: move, to: bz, subject: self}
      effect:
      - {op: draw, count: 1}
    - kind: trigger
      keyword: jigoku_henrei
      when: {event: attack, subject: self}
      if: {cmp: [{count: {zone: graveyard, owner: you}}, '>=', 4]}
      effect:
      - op: may
        body:
        - op: move
          select: {zone: graveyard, owner: you, count: 4}
          to: deck
          reason: put
          position: bottom
          order: choose
          as: paid
        - op: if
          cond: {exists: {ref: paid}}
          then:
          - op: destroy
            select: {zone: bz, owner: opp, filter: {types: [creature]}, count: 1}
    - kind: trigger
      keyword: jigoku_henrei
      when: {event: ability_use, subject: self, not_keyword: jigoku_henrei}
      if: {cmp: [{count: {zone: graveyard, owner: you}}, '>=', 4]}
      effect:
      - op: may
        body:
        - op: move
          select: {zone: graveyard, owner: you, count: 4}
          to: deck
          reason: put
          position: bottom
          order: choose
          as: paid
        - op: if
          cond: {exists: {ref: paid}}
          then:
          - op: destroy
            select: {zone: bz, owner: opp, filter: {types: [creature]}, count: 1}
  - id: XF02
    name: 試験リベルラ改
    types: [creature]
    civs: [water]
    cost: 6
    power: 6000
    races: [テスト]
    mana: 1
    text: 各ターン、はじめて相手が使ったカードの効果で選べない。
    abilities:
    - kind: static
      affects: self
      mod: {first_be_chosen_protection: true}
  - id: XF03
    name: 試験破壊呪文改
    types: [spell]
    civs: [darkness]
    cost: 1
    mana: 1
    text: クリーチャーを1体破壊する。
    spell:
    - op: destroy
      select: {zone: bz, owner: any, filter: {types: [creature]}, count: 1}
  - id: XF04
    name: 試験ドロー呪文改
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: 1枚引く。
    spell:
    - {op: draw, count: 1}
  - id: XF05
    name: 試験標的改
    types: [creature]
    civs: [light]
    cost: 3
    power: 3000
    races: [テスト]
    mana: 1
    text: ''
  - id: XF06
    name: 試験ランドヘッド
    types: [creature]
    civs: [water]
    cost: 3
    power: 3000
    races: ['???', 侵略者]
    mana: 1
    text: 誰も自身のターンを続けて行うことはできない。
    abilities:
    - kind: static
      no_consecutive_turn: true
  - id: XF07
    name: 試験追加ターン呪文
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: 追加ターンを得る。
    spell:
    - {op: extra_turn, player: you}
  - id: XF08
    name: 試験アバレ改
    types: [creature]
    civs: [fire]
    cost: 3
    power: 3000
    races: [テスト]
    mana: 1
    text: アバレチェーン if形。
    abilities:
    - kind: trigger
      when: {event: battle_win, subject: {owner: you, filter: {types: [creature]}}, attacking: true}
      if: {cmp: [{turn_count: {kind: attack, owner: you}}, '<=', 1]}
      abare_chain: true
      effect:
      - {op: draw, count: 1}
    - kind: static
      affects: self
      mod: {abare_chain_second: true}
  - id: XF10
    name: 試験グラディアン改
    types: [creature]
    civs: [fire]
    cost: 5
    power: 7000
    races: [テスト]
    mana: 1
    text: 各ターンに一度、コスト3以下のクリーチャーを捨てる時、すべて出してもよい。
    abilities:
    - kind: replace
      optional: true
      once_per_turn: true
      replace_batch: true
      when: {event: move, from: hand, to: graveyard, reason: discard, subject: {owner: you, filter: {types: [creature], cost_le: 3}}}
      instead:
      - op: move
        select: {ref: event.subject}
        to: bz
        reason: put
      - op: modify
        select: {ref: event.subject}
        mod: {grant: [speed_attacker]}
        duration: end_of_turn
        after_move: true
  - id: XF11
    name: 試験小型改
    types: [creature]
    civs: [fire]
    cost: 2
    power: 2000
    races: [テスト]
    mana: 1
    text: ''
  - id: XF12
    name: 試験捨て呪文改
    types: [spell]
    civs: [darkness]
    cost: 1
    mana: 1
    text: 手札を2枚捨てる。
    spell:
    - op: discard
      select: {zone: hand, owner: you, count: 2}
  - id: XF09
    name: 試験攻撃者改
    types: [creature]
    civs: [fire]
    cost: 3
    power: 9000
    races: [テスト]
    mana: 1
    text: ''
"""


@pytest.fixture(scope="session")
def fr(tmp_path_factory):
    p = tmp_path_factory.mktemp("fixes") / "f_cards.yaml"
    p.write_text(CARDS, encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def _drive(e, want_play=None, yes=True, max_steps=120):
    """want_play のカードを1回実行し、yes/no・順序・選択を捌いて main/attack まで進める。"""
    played = False
    yes_seen = 0
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        ks = [o["key"] for o in d["options"]]
        if want_play and not played and any(k.startswith(f"play:{want_play}") for k in ks):
            played = True
            e.answer([next(i for i, k in enumerate(ks) if k.startswith(f"play:{want_play}"))])
        elif d["kind"] == "yes_no":
            yes_seen += 1
            e.answer([ks.index("yes" if yes else "no")])
        elif d["kind"] == "order_cards":
            e.answer(list(range(len(ks))))
        elif d["kind"] == "choose_cards":
            e.answer([0] * d["min"] if d["min"] else [0])
        elif played and d["kind"] in ("main", "attack", "charge"):
            return yes_seen
        elif "pass" in ks:
            e.answer([ks.index("pass")])
        else:
            e.answer([0])
    raise AssertionError("did not settle")


def test_jigoku_triggers_on_ability_use(fr):
    # 出た時能力（ドロー）の解決開始で地獄返霊が誘発し、支払って破壊できる
    e = setup(fr, {"hand": ["XF01"], "mana": ["XF01"],
                   "graveyard": ["T001", "T002", "T003", "T004"]},
              {"bz": ["XF05"], "shield": ["T006"]})
    yes = _drive(e, want_play="XF01", yes=True)
    assert yes >= 1
    assert e.bz_tops(1) == []  # XF05 破壊


def test_liberla_second_card_can_choose(fr):
    # 最初に使ったのがドロー呪文なら、2枚目の破壊呪文ではリベルラを選べる
    e = setup(fr, {"bz": ["XF02", "XF05"], "shield": ["T001"]},
              {"hand": ["XF04", "XF03"], "mana": ["XF04", "XF03"], "shield": ["T002"]})
    # 相手ターンまで進める
    for _ in range(60):
        d = e.advance()
        ks = [o["key"] for o in d["options"]]
        if e.s.active == 1 and any(k.startswith("play:XF04") for k in ks):
            break
        e.answer([ks.index("pass")] if "pass" in ks else [0])
    _drive(e, want_play="XF04")
    # 破壊呪文でリベルラ（候補先頭のはず）を選べること: 候補に含まれるか確認
    for _ in range(60):
        d = e.advance()
        ks = [o["key"] for o in d["options"]]
        if any(k.startswith("play:XF03") for k in ks):
            e.answer([next(i for i, k in enumerate(ks) if k.startswith("play:XF03"))])
            break
        e.answer([ks.index("pass")] if "pass" in ks else [0])
    for _ in range(60):
        d = e.advance()
        ks = [o["key"] for o in d["options"]]
        if d["kind"] == "choose_cards":
            names = [o.get("name") for o in d["options"]]
            assert "試験リベルラ改" in names
            e.answer([names.index("試験リベルラ改")])
            break
        e.answer([ks.index("pass")] if "pass" in ks else [0])
    else:
        raise AssertionError("no choose_cards")
    for _ in range(60):
        d = e.advance()
        ks = [o["key"] for o in d["options"]]
        if d["kind"] in ("main", "attack", "charge"):
            break
        e.answer([ks.index("pass")] if "pass" in ks else [0])
    assert not any(e.s.cards[c].defn == "XF02" for c in e.bz_tops(0))


def test_no_consecutive_turn_blocks_extra(fr):
    e = setup(fr, {"bz": ["XF06"], "hand": ["XF07"], "mana": ["XF07"], "shield": ["T001"]},
              {"shield": ["T002"]})
    _drive(e, want_play="XF07")
    assert e.s.extra_turns == [0]  # 追加自体は積まれる（no_extra_turn とは別）
    # ターンを終えるまで進め、次のアクティブが相手（連続にならない）ことを確認
    for _ in range(120):
        if e.s.active == 1:
            break
        d = e.advance()
        assert d is not None
        ks = [o["key"] for o in d["options"]]
        e.answer([ks.index("pass")] if "pass" in ks else [0])
    assert e.s.active == 1


def test_abare_chain_if_form_second_attack(fr):
    # battle_win + if turn_count<=1 形が、書き換えで2度目の攻撃でも解決する
    e = setup(fr, {"bz": ["XF08", "XF09", "XF09"]},
              {"bz": ["XF05", "XF05"], "shield": ["T001", "T002", "T003"]})
    for c in e.bz_tops(1):
        e.s.mut_card(c).tapped = True   # クリーチャーを攻撃できる状態にする
    hand0 = None
    attacks = 0
    for _ in range(160):
        d = e.advance()
        assert d is not None
        ks = [o["key"] for o in d["options"]]
        if hand0 is None:
            hand0 = len(e.zlist("hand", 0))
        atk = [k for k in ks if k.startswith("attack:XF09:") and ":player" not in k]
        if atk and attacks < 2:
            attacks += 1
            e.answer([ks.index(atk[0])])
        elif attacks >= 2 and d["kind"] in ("attack", "main"):
            break
        elif "pass" in ks:
            e.answer([ks.index("pass")])
        else:
            e.answer([0])
    assert attacks == 2
    # 1度目・2度目ともドロー（手札+2、シールド追加なし）
    assert len(e.zlist("hand", 0)) - hand0 == 2


def test_batch_token_unique(fr):
    e = setup(fr, {"bz": ["XF10"]}, {"shield": ["T001"]})  # replace_batch 持ち在場時のみ batch_id が付く
    ev = [{"ev": "move", "subject": e.s.ref(e.bz_tops(0)[0]), "to": "graveyard", "reason": "discard"}]
    t1 = e.ev_task([dict(ev[0])])
    t2 = e.ev_task([dict(ev[0])])
    assert e._batch_token(t1) != e._batch_token(t2)


def test_replace_batch_decline_is_all_or_none(fr):
    # 束の1枚目で断ったら、2枚目も再提示されず両方墓地へ行く（部分適用なし）
    e = setup(fr, {"bz": ["XF10"], "hand": ["XF12", "XF11", "XF11"], "mana": ["XF12"]},
              {"shield": ["T001"]})
    asks = 0
    for _ in range(80):
        d = e.advance()
        assert d is not None
        ks = [o["key"] for o in d["options"]]
        if any(k.startswith("play:XF12") for k in ks):
            e.answer([next(i for i, k in enumerate(ks) if k.startswith("play:XF12"))])
        elif d["kind"] == "choose_replacement":
            asks += 1
            e.answer([ks.index("decline")])
        elif d["kind"] == "choose_cards":
            names = [o.get("name") for o in d["options"]]
            idx = [i for i, n in enumerate(names) if n == "試験小型改"]
            e.answer(idx[:d["max"]])
        elif d["kind"] in ("main", "attack") and any(e.s.cards[c].defn == "XF12" for c in e.zlist("graveyard", 0)):
            break
        elif "pass" in ks:
            e.answer([ks.index("pass")])
        else:
            e.answer([0])
    assert asks == 1
    assert sum(1 for c in e.zlist("graveyard", 0) if e.s.cards[c].defn == "XF11") == 2
    assert not any(e.s.cards[c].defn == "XF11" for c in e.bz_tops(0))
