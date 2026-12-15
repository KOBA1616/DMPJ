"""copy_q（dmr03-008 スペース・セブ・ポセイドン）と q 印。

- q 印 `q: true`: スペース・チャージの q 能力（trigger のみ）。既存42枚・55件へ
  遡及付与した（原文の q 出現数-1 と能力数の一致で機械特定。形だけ同じ非 q の
  マナ移動 trigger には付けていない）。proto の T045 にも2件。
- copy_q: 常在型宣言 {owner, filter}。バトルゾーンの供給源（印刷特性で判定、
  自身除く）の印刷 q 能力を安定負添字で得る。gain で得た q や種族追加で
  エイリアン化した供給源は対象外（割り切りはポセイドンの notes に明記）。
- 第3能力: choose イベントの cause 帰属（by/cause_kind/cause_defn/cause_types）
  で「相手の呪文／相手のクリーチャーの能力によって相手が選ぶ時」に厳密化。
"""
import json
import pathlib

import pytest
import yaml
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import DefError, card_yaml_files, load_tables, parse_card
from tests._conv_cache import all_cards, find, proto_card

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"
POSEIDON = "dmr03-008"
DONOR = "dm26rp2-045"      # 鎧亜寄生パラス・ピエロ（エイリアン、q 水：1枚引く）
DONOR_ONCE = "dm26rp2-038"  # 鎧亜寄生パラス・マジシャン（エイリアン、q 自然・各ターン1度）

SYNTHETIC = """
cards:
  - id: XQ01
    name: 試験エイリアンq水
    types: [creature]
    civs: [water]
    cost: 2
    power: 2000
    races: [エイリアン]
    mana: 1
    text: ''
    abilities:
    - kind: trigger
      q: true
      when: {event: move, to: mana, subject: {owner: you, filter: {civs: [water]}}}
      effect:
      - op: may
        body:
        - op: draw
          player: you
          count: 1
  - id: XQ02
    name: 試験エイリアンq自然一度
    types: [creature]
    civs: [nature]
    cost: 2
    power: 2000
    races: [エイリアン]
    mana: 1
    text: ''
    abilities:
    - kind: trigger
      q: true
      once_per_turn: true
      when: {event: move, to: mana, subject: {owner: you, filter: {civs: [nature]}}}
      effect:
      - op: may
        body:
        - op: draw
          player: you
          count: 1
  - id: XQ03
    name: 試験非エイリアンq水
    types: [creature]
    civs: [water]
    cost: 2
    power: 2000
    races: [テスト]
    mana: 1
    text: ''
    abilities:
    - kind: trigger
      q: true
      when: {event: move, to: mana, subject: {owner: you, filter: {civs: [water]}}}
      effect:
      - op: may
        body:
        - op: draw
          player: you
          count: 1
  - id: XQ04
    name: 試験エイリアン非q水
    types: [creature]
    civs: [water]
    cost: 2
    power: 2000
    races: [エイリアン]
    mana: 1
    text: ''
    abilities:
    - kind: trigger
      when: {event: move, to: mana, subject: {owner: you, filter: {civs: [water]}}}
      effect:
      - op: may
        body:
        - op: draw
          player: you
          count: 1
  - id: XQ05
    name: 試験水マナ
    types: [creature]
    civs: [water]
    cost: 1
    power: 1000
    races: [テスト]
    mana: 1
    text: ''
  - id: XQ06
    name: 試験火マナ
    types: [creature]
    civs: [fire]
    cost: 1
    power: 1000
    races: [テスト]
    mana: 1
    text: ''
  - id: XQ07
    name: 試験エイリアン通常
    types: [creature]
    civs: [water]
    cost: 2
    power: 2000
    races: [エイリアン]
    mana: 1
    text: ''
  - id: XQ08
    name: 試験通常クリーチャー
    types: [creature]
    civs: [water]
    cost: 2
    power: 2000
    races: [テスト]
    mana: 1
    text: ''
  - id: XQ10
    name: 試験選択バウンス呪文
    types: [spell]
    civs: [fire]
    cost: 1
    mana: 1
    text: クリーチャーを1体選び、持ち主の手札に戻す。
    spell:
    - op: bounce
      select: {zone: bz, owner: any, count: 1, filter: {types: [creature]}}
  - id: XQ11
    name: 試験選択クリーチャー
    types: [creature]
    civs: [fire]
    cost: 2
    power: 2000
    races: [テスト]
    mana: 1
    text: ''
    abilities:
    - kind: trigger
      when: {event: move, to: bz, subject: self}
      effect:
      - op: bounce
        select: {zone: bz, owner: opp, count: 1, filter: {types: [creature]}}
  - id: XQ12
    name: 試験選択タマシード
    types: [tamaseed]
    civs: [fire]
    cost: 2
    races: [テスト]
    mana: 1
    text: ''
    abilities:
    - kind: trigger
      when: {event: move, to: bz, subject: self}
      effect:
      - op: bounce
        select: {zone: bz, owner: opp, count: 1, filter: {types: [creature]}}
  - id: XQ13
    name: 試験相手選択呪文
    types: [spell]
    civs: [fire]
    cost: 1
    mana: 1
    text: 相手はクリーチャーを1体選び、持ち主の手札に戻す。
    spell:
    - op: bounce
      select: {zone: bz, owner: any, count: 1, chooser: opp, filter: {types: [creature]}}
  - id: XQ15
    name: 試験マナ置き呪文
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: 自分の手札の自然のカードを1枚マナゾーンに置く。
    spell:
    - op: move
      select: {zone: hand, owner: you, count: 1, filter: {civs: [nature]}}
      to: mana
      reason: charge
  - id: XQ16
    name: 試験自然マナ
    types: [creature]
    civs: [nature]
    cost: 1
    power: 1000
    races: [テスト]
    mana: 1
    text: ''
"""


@pytest.fixture(scope="module")
def qr(tmp_path_factory):
    real = [find(str(CONV), cid) for cid in (POSEIDON, DONOR, DONOR_ONCE)]
    assert all(real)
    synth = yaml.safe_load(SYNTHETIC)["cards"]
    p = tmp_path_factory.mktemp("copyq") / "q_cards.yaml"
    p.write_text(yaml.safe_dump({"cards": real + synth}, allow_unicode=True),
                 encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def _bz(e, defn, controller=None):
    return [c for c in e.bz_tops(controller) if e.s.cards[c].defn == defn]


def _one(e, defn, controller=None):
    got = _bz(e, defn, controller)
    assert len(got) == 1, (defn, got)
    return got[0]


def _step(e, play=None, choose_name=None, yes=True):
    d = e.advance()
    assert d is not None
    ks = [o["key"] for o in d["options"]]
    if play and any(k.startswith(f"play:{play}") for k in ks):
        e.answer([next(i for i, k in enumerate(ks) if k.startswith(f"play:{play}"))])
    elif d["kind"] == "yes_no":
        e.answer([ks.index("yes" if yes else "no")])
    elif d["kind"] == "choose_cards":
        names = [o.get("name") for o in d["options"]]
        if choose_name and choose_name in names:
            e.answer([names.index(choose_name)])
        else:
            e.answer([0] * d["min"] if d["min"] else [0])
    elif d["kind"] == "order_cards":
        e.answer(list(range(len(ks))))
    elif "pass" in ks:
        e.answer([ks.index("pass")])
    else:
        e.answer([0])
    return d


def _play(e, defn, choose_name=None, max_steps=120):
    played = False
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        ks = [o["key"] for o in d["options"]]
        if not played and any(k.startswith(f"play:{defn}") for k in ks):
            played = True
            e.answer([next(i for i, k in enumerate(ks) if k.startswith(f"play:{defn}"))])
        elif played and d["kind"] in ("main", "attack", "charge"):
            return
        else:
            if d["kind"] == "yes_no":
                e.answer([ks.index("yes")])
            elif d["kind"] == "choose_cards":
                names = [o.get("name") for o in d["options"]]
                if choose_name and choose_name in names:
                    e.answer([names.index(choose_name)])
                else:
                    e.answer([0] * d["min"] if d["min"] else [0])
            elif d["kind"] == "order_cards":
                e.answer(list(range(len(ks))))
            elif "pass" in ks:
                e.answer([ks.index("pass")])
            else:
                e.answer([0])
    raise AssertionError(f"did not settle after playing {defn}")


def _charge(e, defn):
    """charge 決定で defn をマナに置き、誘発の待機列を返す（解決はしない）。"""
    d = e.advance()
    assert d is not None and d["kind"] == "charge", d
    ks = [o["key"] for o in d["options"]]
    e.answer([ks.index(f"charge:{defn}")])
    d = e.advance()
    pending = [(p["defn"], p["ab"]) for p in e.s.pending]
    return d, pending


def _resolve_yes(e, max_steps=60):
    """待機中の誘発をすべて yes で解決し、main/attack/charge に戻るまで進める。"""
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        if d["kind"] in ("main", "attack", "charge"):
            return d
        ks = [o["key"] for o in d["options"]]
        if d["kind"] == "yes_no":
            e.answer([ks.index("yes")])
        elif d["kind"] == "order_cards":
            e.answer(list(range(len(ks))))
        elif d["kind"] == "choose_cards":
            e.answer([0] * d["min"] if d["min"] else [0])
        elif "pass" in ks:
            e.answer([ks.index("pass")])
        else:
            e.answer([0])
    raise AssertionError("did not settle")


def _pass_turn(e, max_steps=120):
    """相手のターンに入るまで pass で進める。"""
    start_active = e.s.active
    for _ in range(max_steps):
        if e.s.active != start_active:
            return
        _step(e)
    raise AssertionError("turn did not pass")


# --- データ形 -------------------------------------------------------------

def test_poseidon_registered_and_q_marks():
    card = find(str(CONV), POSEIDON)
    assert card is not None
    assert card["name"] == "スペース・セブ・ポセイドン"
    assert (card["civs"], card["cost"], card["power"]) == (["water"], 5, 5000)
    assert card["races"] == ["マーフォーク", "エイリアン"]
    static, third = card["abilities"]
    assert static == {"kind": "static",
                      "copy_q": {"owner": "you",
                                 "filter": {"races": ["エイリアン"],
                                            "not_name": "スペース・セブ・ポセイドン"}}}
    assert third["kind"] == "trigger"
    assert third["when"] == {"event": "choose", "player": "opp",
                             "subject": {"owner": "you", "other": True,
                                         "filter": {"races": ["エイリアン"],
                                                    "types": ["creature"]}},
                             "cause": {"by": "opp", "kind": ["spell", "ability"],
                                       "types": ["spell", "creature"]}}
    assert third["effect"] == [{"op": "may",
                                "body": [{"op": "draw", "player": "you", "count": 1}]}]
    assert "印刷 q 能力のみ" in card["source"]["notes"]
    rejects = [json.loads(x) for x in REJECTS.read_text(encoding="utf-8").splitlines() if x]
    assert POSEIDON not in {r["id"] for r in rejects}
    # 既存スペース・チャージ札42枚・55件に q 印。形だけ同じ非 q には付いていない
    marked = [(c["id"], sum(1 for ab in c.get("abilities") or [] if ab.get("q")))
              for c in all_cards(str(CONV))]
    marked = [(cid, n) for cid, n in marked if n]
    assert len(marked) == 42 and sum(n for _, n in marked) == 55
    for cid in ("dm24bd5-033", "dm25rp2-sp5", "dmr21-008", "dmr22-007", "dmex15-b054"):
        c = find(str(CONV), cid)
        assert not any(ab.get("q") for ab in c.get("abilities") or []), cid
    t045 = proto_card("T045")
    assert [ab.get("q") for ab in t045["abilities"]] == [True, True]


def test_q_copy_q_vocab_validation_and_schema():
    tables = load_tables()
    base = {"id": "XQ99", "name": "試験", "types": ["creature"], "civs": ["water"],
            "cost": 1, "power": 1000, "races": ["テスト"], "mana": 1, "text": ""}
    ok = dict(base, abilities=[
        {"kind": "static", "copy_q": {"owner": "you", "filter": {"races": ["エイリアン"]}}},
        {"kind": "trigger", "q": True,
         "when": {"event": "move", "to": "mana", "subject": {"owner": "you"}},
         "effect": [{"op": "draw", "count": 1}]},
        {"kind": "trigger",
         "when": {"event": "choose", "player": "opp", "subject": {"owner": "you"},
                  "cause": {"by": "opp", "kind": ["spell", "ability"],
                            "types": ["spell", "creature"]}},
         "effect": [{"op": "draw", "count": 1}]},
    ])
    assert parse_card(ok, tables) is not None
    for bad_ab in (
        {"kind": "static", "q": True},                                  # q は trigger のみ
        {"kind": "trigger", "q": False,
         "when": {"event": "move", "to": "mana", "subject": {"owner": "you"}},
         "effect": [{"op": "draw", "count": 1}]},
        {"kind": "trigger", "copy_q": {"filter": {}},                   # copy_q は static のみ
         "when": {"event": "move", "to": "mana", "subject": {"owner": "you"}},
         "effect": [{"op": "draw", "count": 1}]},
        {"kind": "static", "copy_q": {"owner": "both", "filter": {}}},
        {"kind": "static", "copy_q": {"owner": "you"}},                 # filter 必須
        {"kind": "static", "copy_q": {"filter": {"no_such_filter": 1}}},
        {"kind": "trigger",
         "when": {"event": "choose", "subject": {"owner": "you"},
                  "cause": {"by": "opp", "types": ["no_such_type"]}},
         "effect": [{"op": "draw", "count": 1}]},
    ):
        with pytest.raises(DefError):
            parse_card(dict(base, abilities=[bad_ab]), tables)
    schema = json.loads((ROOT / "data" / "schema" / "card.schema.json")
                        .read_text(encoding="utf-8"))
    defs = schema["$defs"]
    assert defs["ability"]["properties"]["q"] == {"type": "boolean"}
    assert "copy_q" in defs["ability"]["properties"]
    assert "types" in defs["when"]["properties"]["cause"]["properties"]


# --- コピー本体 -----------------------------------------------------------

def test_copy_triggers_alongside_donor(qr):
    # (a) エイリアン q 持ちと並べて該当文明マナを置くと、供給源とポセイドン
    # 両方の誘発が並ぶ（実ゲーム進行・誘発索引経由）
    e = setup(qr, {"bz": [POSEIDON, DONOR], "hand": [POSEIDON]})
    d, pending = _charge(e, POSEIDON)   # 水マナを置く
    assert sorted(defn for defn, _ in pending) == sorted([POSEIDON, DONOR])
    copied = [ab for defn, ab in pending if defn == POSEIDON]
    assert len(copied) == 1 and copied[0] <= -20000   # 安定負添字
    _resolve_yes(e)
    assert len(e.zlist("hand", 0)) == 2   # charge -1 ＋ 供給源とコピーで2枚引く


def test_copy_civ_mismatch_no_trigger(qr):
    # (b) 文明不一致では供給源もコピーも誘発しない
    e = setup(qr, {"bz": [POSEIDON, DONOR], "hand": ["XQ06"]})   # 火マナ
    d, pending = _charge(e, "XQ06")
    assert pending == []
    assert len(e.zlist("hand", 0)) == 0


def test_copy_follows_donor_in_and_out(qr):
    # (c) 供給源の出入りでコピーが追随する
    e = setup(qr, {"bz": [POSEIDON], "hand": ["XQ01", "XQ10"],
                   "mana": ["XQ05", "XQ05", "XQ06"]})
    poseidon = _one(e, POSEIDON, 0)
    assert not [i for i, _ in e.abilities(poseidon, "trigger") if i <= -20000]
    _step(e)   # charge は pass（手札を残す）
    _play(e, "XQ01")
    copied = [(i, ab) for i, ab in e.abilities(poseidon, "trigger") if i <= -20000]
    assert len(copied) == 1 and copied[0][1].get("q")
    _play(e, "XQ10", choose_name="試験エイリアンq水")   # 供給源を手札に戻す
    assert not _bz(e, "XQ01", 0)
    assert not [i for i, _ in e.abilities(poseidon, "trigger") if i <= -20000]


def test_two_poseidons_one_donor_three_triggers(qr):
    # (d) ポセイドン2体＋q 持ち1体で誘発3つ（ポセイドン同士はコピーしない）
    e = setup(qr, {"bz": [POSEIDON, POSEIDON, DONOR], "hand": ["XQ05"]})
    d, pending = _charge(e, "XQ05")
    assert len(pending) == 3
    assert sorted(defn for defn, _ in pending) == sorted([POSEIDON, POSEIDON, DONOR])
    _resolve_yes(e)
    assert len(e.zlist("hand", 0)) == 3


def test_non_alien_q_and_non_q_alien_not_copied(qr):
    # (e) 非エイリアンの q と、形だけ同じ非 q エイリアンはコピーされない。
    # 相手のエイリアン q もコピーしない（owner: you）
    e = setup(qr, {"bz": [POSEIDON, "XQ03", "XQ04"], "hand": ["XQ05"]},
              {"bz": ["XQ01"]})
    poseidon = _one(e, POSEIDON, 0)
    assert not [i for i, _ in e.abilities(poseidon, "trigger") if i <= -20000]
    d, pending = _charge(e, "XQ05")
    assert sorted(defn for defn, _ in pending) == ["XQ03", "XQ04"]   # 自前だけ


def test_once_per_turn_copy_is_separate_frame(qr):
    # (f) once_per_turn q のコピーは別枠: 供給源が今ターン使用済みでも、
    # 後から出たポセイドンのコピーは誘発する（供給源自身は再誘発しない）
    e = setup(qr, {"bz": ["XQ02"], "hand": ["XQ16", POSEIDON, "XQ15", "XQ16"],
                   "mana": ["XQ05"] * 6})
    d, pending = _charge(e, "XQ16")   # 自然マナ: 供給源の q が誘発（1度枠を消費。単独誘発は解決中の yes_no になる）
    assert d["kind"] == "yes_no" and pending == []
    _resolve_yes(e)
    _play(e, POSEIDON)
    _play(e, "XQ15", choose_name="試験自然マナ")   # 2枚目の自然マナを置く
    # _play は解決まで進めるので、引けた枚数で判定する:
    # 手札 4 -charge1 +draw1 -poseidon1 -spell1 -mana1 +copy draw1 = 2
    assert len(e.zlist("hand", 0)) == 2
    assert _bz(e, POSEIDON, 0)


# --- 第3能力（choose の cause 帰属） ---------------------------------------

def _opp_plays(e, defn, choose_name):
    _pass_turn(e)
    _play(e, defn, choose_name=choose_name)


def test_third_ability_opp_spell_and_creature(qr):
    # (g) 相手呪文で他のエイリアンが選ばれた時だけ引ける
    e = setup(qr, {"bz": [POSEIDON, "XQ07"]},
              {"hand": ["XQ10"], "mana": ["XQ06"]})
    _opp_plays(e, "XQ10", "試験エイリアン通常")
    # 手札: ターン開始ドロー1＋バウンスで戻ったエイリアン＋第3能力ドロー1
    assert len(e.zlist("hand", 0)) == 3
    assert not _bz(e, "XQ07", 0)          # 選ばれたエイリアンは手札へ

    # 相手クリーチャーの能力でも引ける
    e = setup(qr, {"bz": [POSEIDON, "XQ07"]},
              {"hand": ["XQ11"], "mana": ["XQ06", "XQ06"]})
    _opp_plays(e, "XQ11", "試験エイリアン通常")
    assert len(e.zlist("hand", 0)) == 3   # 同上（ドローあり）

    # 相手タマシードの能力では引けない（cause.types で厳密化）
    e = setup(qr, {"bz": [POSEIDON, "XQ07"]},
              {"hand": ["XQ12"], "mana": ["XQ06", "XQ06"]})
    _opp_plays(e, "XQ12", "試験エイリアン通常")
    assert len(e.zlist("hand", 0)) == 2   # ターン開始ドロー＋バウンスのみ
    assert not _bz(e, "XQ07", 0)   # 選択自体は起きている


def test_third_ability_negative_cases(qr):
    # 自身が選ばれた時は引けない（other: true）
    e = setup(qr, {"bz": [POSEIDON, "XQ07"]},
              {"hand": ["XQ10"], "mana": ["XQ06"]})
    _opp_plays(e, "XQ10", "スペース・セブ・ポセイドン")
    assert len(e.zlist("hand", 0)) == 2   # ドロー無し

    # 非エイリアンが選ばれた時は引けない
    e = setup(qr, {"bz": [POSEIDON, "XQ08"]},
              {"hand": ["XQ10"], "mana": ["XQ06"]})
    _opp_plays(e, "XQ10", "試験通常クリーチャー")
    assert len(e.zlist("hand", 0)) == 2   # ドロー無し

    # 自分起因（自分の呪文で相手に選ばせる）では引けない
    e = setup(qr, {"bz": [POSEIDON, "XQ07"], "hand": ["XQ13", "XQ06"],
                   "mana": ["XQ06"]})
    _step(e)   # charge pass
    _play(e, "XQ13", choose_name="試験エイリアン通常")
    assert not _bz(e, "XQ07", 0)   # 相手が選んで手札に戻った
    assert len(e.zlist("hand", 0)) == 2   # 残り手札1＋バウンス1（ドロー無し）
