"""look_replacement（dm26ex2-056 飛ベル津バサ「曲通風」）。

「相手が自身の山札を1枚以上見る時または表向きにする時、相手はかわりに自身の
山札の上から1枚を表向きにする」を常在型 static mod look_replacement: true で表す。
共通接点は無く、見る／表向きにする各経路のプール生成箇所で上1枚に切り詰める:

A. select の look: true（通常選択・合計制限／逐次選択・count: all 束縛形）
B. mekurade  C. yobinion  D. reveal_until（same_name 形含む）
E. gachinko（元々上1枚で恒等。無変更が正しいことを固定）
F. デッキ進化めくり（blind／stack_all は裏向きで対象外）
G. look 無し山札サーチ（filter 付き・count が all でない。filter 無し・
   count: all・chooser: random は見ていない選択と区別できないため対象外）
H. choose の reveal: true で山札形

意味論は裁定未確認の解釈（カード notes にも明記）: 置換されるのは見る／表向きに
する部分行為で、プールを上1枚に置き換え、後続処理はその1枚に対して続行する。
公開札は山札内に表向き状態として残らず公開記録のみ。複数回見る場合は回ごとに
置換。山札0枚は何も起きず、1枚はその1枚を公開して続行する。
自分が相手の山札を見る形（owner: opp・chooser: you）は対象外。ただし
owner: opp・count: all 束縛形は「相手が自身の山札を表向きにして自分が選ぶ」形と
符号化が曖昧で、現行符号化では対象外になる（notes 明記）。
"""
import json
import pathlib

import pytest
import yaml
from conftest import setup

from dmsim.base.workspace import load_rules
from dmsim.cards.defs import DefError, card_yaml_files, load_tables, parse_card
from dmsim.engine.rustcore import _is_plain
from tests._conv_cache import find

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONV = ROOT / "data" / "cards" / "converted.yaml"
REJECTS = ROOT / "data" / "cards" / "raw" / "rejects.jsonl"
SCHEMA = ROOT / "data" / "schema" / "card.schema.json"

SYNTHETIC = """
cards:
  - id: XL00
    name: 試験曲通風
    types: [creature]
    civs: [water]
    cost: 2
    power: 2000
    races: [テスト]
    mana: 1
    text: 相手が自身の山札を見る時または表向きにする時、相手はかわりに自身の山札の上から1枚を表向きにする。
    abilities:
    - kind: static
      affects: self
      mod: {look_replacement: true}
  - id: XL01
    name: 試験対象獣
    types: [creature]
    civs: [water]
    cost: 3
    power: 3000
    races: [テスト]
    mana: 1
    text: ''
  - id: XL02
    name: 試験対象呪文
    types: [spell]
    civs: [water]
    cost: 2
    mana: 1
    text: カードを1枚引く。
    spell:
    - op: draw
      count: 1
  - id: XL10
    name: 試験A通常look
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: 山札の上から3枚を見て、クリーチャーを1体まで手札に加える。
    spell:
    - op: move
      select: {zone: deck, owner: you, from_top: 3, look: true, filter: {types: [creature]}, count: 1, up_to: true}
      to: hand
      reason: put
  - id: XL11
    name: 試験A逐次look
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: 山札を見て、合計コスト10以下のクリーチャーを好きな数手札に加える。
    spell:
    - op: move
      select: {zone: deck, owner: you, look: true, filter: {types: [creature]}, count: any, total_cost_le: 10}
      to: hand
      reason: put
  - id: XL24
    name: 試験A束縛look
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: 山札の上から3枚を見て、それらを手札に加える。
    spell:
    - op: move
      select: {zone: deck, owner: you, from_top: 3, look: true, count: all}
      to: hand
      reason: put
  - id: XL12
    name: 試験Bメクレイド
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: メクレイド3。
    spell:
    - op: mekurade
      look: 3
      count: 1
      filter: {types: [creature]}
  - id: XL13
    name: 試験Cヨビニオン
    types: [creature]
    civs: [water]
    cost: 5
    power: 5000
    races: [テスト]
    mana: 1
    text: 出た時、ヨビニオンする。
    abilities:
    - kind: trigger
      when: {event: move, to: bz, subject: self}
      effect:
      - op: yobinion
  - id: XL14
    name: 試験D表向き
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: クリーチャーが出るまで表向きにし、それを手札に加え、残りを墓地に置く。
    spell:
    - op: reveal_until
      filter: {types: [creature]}
      as: hit
    - op: move
      select: {ref: hit}
      to: hand
      reason: put
    - op: move
      select: {ref: hit_rest}
      to: graveyard
      reason: put
  - id: XL25
    name: 試験D同名表向き
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: 同じ名前のカードが2枚出るまで表向きにし、それらを手札に加え、残りを墓地に置く。
    spell:
    - op: reveal_until
      same_name: 2
      as: hit
    - op: move
      select: {ref: hit}
      to: hand
      reason: put
    - op: move
      select: {ref: hit_rest}
      to: graveyard
      reason: put
  - id: XL15
    name: 試験Eガチンコ
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: ガチンコ・ジャッジする。
    spell:
    - op: gachinko
      times: 1
  - id: XL16
    name: 試験Fデッキ進化
    types: [creature, evolution]
    civs: [water]
    cost: 4
    power: 5000
    races: [テスト]
    mana: 1
    evolve_from: {types: [creature]}
    deck_evolution: {count: 3, rest_to: graveyard}
    text: Mデッキ進化。
  - id: XL17
    name: 試験F裏向きデッキ進化
    types: [creature, evolution]
    civs: [water]
    cost: 4
    power: 5000
    races: [テスト]
    mana: 1
    evolve_from: {types: [creature]}
    deck_evolution: {count: 3, blind: true}
    text: 裏向きデッキ進化。
  - id: XL18
    name: 試験Fデッキ進化GV
    types: [creature, evolution]
    civs: [water]
    cost: 4
    power: 5000
    races: [テスト]
    mana: 1
    evolve_from: {types: [creature]}
    deck_evolution: {count: 2, blind: true, stack_all: true}
    text: デッキ進化GV。
  - id: XL19
    name: 試験Gサーチ
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: 山札からクリーチャーを1体探して手札に加え、山札をシャッフルする。
    spell:
    - op: move
      select: {zone: deck, owner: you, filter: {types: [creature]}, count: 1, up_to: true}
      to: hand
      reason: put
    - op: shuffle
  - id: XL26
    name: 試験Gフィルタ無し
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: 山札からカードを1枚選んで手札に加える。
    spell:
    - op: move
      select: {zone: deck, owner: you, count: 1}
      to: hand
      reason: put
  - id: XL27
    name: 試験G全束縛
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: 山札にあるクリーチャーをすべて手札に加える。
    spell:
    - op: move
      select: {zone: deck, owner: you, filter: {types: [creature]}, count: all}
      to: hand
      reason: put
  - id: XL28
    name: 試験G無作為
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: 山札のクリーチャーを見ないで1体選んで手札に加える。
    spell:
    - op: move
      select: {zone: deck, owner: you, filter: {types: [creature]}, count: 1, chooser: random}
      to: hand
      reason: put
  - id: XL20
    name: 試験H表向き束縛
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: 山札の上から3枚を表向きにし、それらを手札に加える。
    spell:
    - op: choose
      select: {zone: deck, owner: you, from_top: 3, count: all}
      reveal: true
      as: looked
    - op: move
      select: {ref: looked}
      to: hand
      reason: put
  - id: XL21
    name: 試験H表向きサーチ
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: 山札からクリーチャーを1体選んで表向きにし、手札に加える。
    spell:
    - op: choose
      select: {zone: deck, owner: you, filter: {types: [creature]}, count: 1}
      reveal: true
      as: picked
    - op: move
      select: {ref: picked}
      to: hand
      reason: put
  - id: XL30
    name: 試験H下から表向き
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: 山札の下から3枚を表向きにし、それらを手札に加える。
    spell:
    - op: choose
      select: {zone: deck, owner: you, from_bottom: 3, look: true, count: all}
      reveal: true
      as: looked
    - op: move
      select: {ref: looked}
      to: hand
      reason: put
  - id: XL22
    name: 試験相手山札look
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: 相手の山札の上から3枚を見て、クリーチャーを1体まで手札に加える。
    spell:
    - op: move
      select: {zone: deck, owner: opp, from_top: 3, look: true, filter: {types: [creature]}, count: 1, up_to: true}
      to: hand
      reason: put
  - id: XL29
    name: 試験相手サーチ
    types: [spell]
    civs: [water]
    cost: 1
    mana: 1
    text: 相手は自身の山札からクリーチャーを1体探して手札に加える。
    spell:
    - op: move
      select: {zone: deck, owner: opp, chooser: opp, filter: {types: [creature]}, count: 1, up_to: true}
      to: hand
      reason: put
"""


@pytest.fixture(scope="module")
def lr(tmp_path_factory):
    real = find(str(CONV), "dm26ex2-056")
    assert real is not None
    synth = yaml.safe_load(SYNTHETIC)["cards"]
    p = tmp_path_factory.mktemp("look_repl") / "xl_cards.yaml"
    p.write_text(yaml.safe_dump({"cards": [real] + synth}, allow_unicode=True),
                 encoding="utf-8")
    return load_rules(card_yaml_files() + [p])


def _arrange_deck(e, p, top_defns):
    """山札の上から top_defns の順に並べ替え、その cid リストを返す。"""
    rest = list(e.s.zones["deck"][p])
    chosen = []
    for dfn in top_defns:
        c = next(c for c in rest if e.s.cards[c].defn == dfn)
        rest.remove(c)
        chosen.append(c)
    e.s.zones["deck"][p] = chosen + rest
    return chosen


def _play(e, defn, choose_name="試験対象獣", max_steps=200, allow_end=False):
    """defn を実行し、解決が落ち着くまで進める。途中の決定を記録して返す。"""
    played = False
    decisions = []
    for _ in range(max_steps):
        d = e.advance()
        if d is None and allow_end:
            return decisions
        assert d is not None, f"game ended while playing {defn}"
        ks = [o["key"] for o in d["options"]]
        decisions.append(d)
        if not played and any(k.startswith(f"play:{defn}") for k in ks):
            played = True
            e.answer([next(i for i, k in enumerate(ks)
                           if k.startswith(f"play:{defn}"))])
        elif played and d["kind"] in ("main", "attack", "charge"):
            return decisions
        elif d["kind"] == "yes_no":
            e.answer([ks.index("yes")])
        elif d["kind"] in ("choose_cards", "choose_evo_source"):
            names = [o.get("name") for o in d["options"]]
            if choose_name and choose_name in names:
                e.answer([names.index(choose_name)])
            elif d["options"]:
                e.answer([0])
            else:
                e.answer([])
        elif d["kind"] == "order_cards":
            e.answer(list(range(len(ks))))
        elif "pass" in ks:
            e.answer([ks.index("pass")])
        else:
            e.answer([0])
    raise AssertionError(f"did not settle after playing {defn}")


def _pub(e, kind=None, cid=None):
    return [r for r in e.s.pub
            if (kind is None or r["kind"] == kind)
            and (cid is None or r.get("cid") == cid)]


def _zone_defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _setup(lr, spell, deck, source=True, mana=1, p1_deck=None, p0_bz=None):
    p0 = {"hand": [spell], "mana": ["XL02"] * mana, "deck": list(deck)}
    if p0_bz:
        p0["bz"] = p0_bz
    p1 = {}
    if source:
        p1["bz"] = ["XL00"]
    if p1_deck:
        p1["deck"] = list(p1_deck)
    e = setup(lr, p0, p1)
    tops = _arrange_deck(e, 0, list(deck))
    p1_tops = _arrange_deck(e, 1, list(p1_deck)) if p1_deck else []
    return e, tops, p1_tops


# --- データ形・語彙 -------------------------------------------------------

def test_real_card_registered():
    card = find(str(CONV), "dm26ex2-056")
    assert card is not None
    assert card["name"] == "飛ベル津バサ「曲通風」"
    assert card["keywords"] == ["g_strike"]
    assert {"kind": "static", "affects": "self",
            "mod": {"look_replacement": True}} in card["abilities"]
    # ジャストダイバーは partial どおり
    assert any(ab["kind"] == "trigger" for ab in card["abilities"])
    notes = card["source"]["notes"]
    assert "裁定未確認" in notes and "owner: opp・count: all" in notes
    rejects = [json.loads(x) for x in REJECTS.read_text(encoding="utf-8").splitlines() if x]
    assert "dm26ex2-056" not in {r["id"] for r in rejects}


def test_vocab_validation_and_schema():
    tables = load_tables()
    base = {"id": "XL99", "name": "試験", "types": ["creature"], "civs": ["water"],
            "cost": 2, "power": 2000, "races": ["テスト"], "mana": 1, "text": ""}
    ok = dict(base, abilities=[{"kind": "static", "affects": "self",
                                "mod": {"look_replacement": True}}])
    assert parse_card(ok, tables) is not None
    for bad in (False, "yes", 1):
        with pytest.raises(DefError):
            parse_card(dict(base, abilities=[{"kind": "static", "affects": "self",
                                              "mod": {"look_replacement": bad}}]),
                       tables)
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert schema["$defs"]["mod"]["properties"]["look_replacement"] == {"const": True}
    assert "look_replacement" in schema["$defs"]["mod"]["propertyNames"]["enum"]


def test_not_rust_plain(lr):
    # 新 mod は plain 判定で落ち、Rust 経路ではなく Python 経路になる
    assert _is_plain(lr.cards["dm26ex2-056"]) is False
    assert _is_plain(lr.cards["XL00"]) is False


# --- A. select look -------------------------------------------------------

def test_a_look_pool_truncated_to_top(lr):
    e, (top, second, _), _ = _setup(lr, "XL10", ["XL02", "XL01", "XL01"])
    decisions = _play(e, "XL10")
    assert "XL01" not in _zone_defns(e, "hand", 0)   # 2枚目以降は見られない
    assert e.s.zones["deck"][0][0] == top            # 上1枚は山札に残る
    assert e.s.cards[second].zone == "deck"
    assert len(_pub(e, "reveal", top)) == 1          # 表向きにした記録は1回だけ
    assert not e.s.cards[top].face_up                # 山札内に表向き状態は残らない
    assert not any(d["kind"] == "choose_cards" for d in decisions)


def test_a_look_without_source_is_normal(lr):
    e, (top, second, _), _ = _setup(lr, "XL10", ["XL02", "XL01", "XL01"],
                                    source=False)
    _play(e, "XL10")
    assert e.s.cards[second].zone == "hand"
    assert _pub(e, "reveal") == []


def test_a_look_top_matches_pool_is_top_only(lr):
    e, (top, second, _), _ = _setup(lr, "XL10", ["XL01", "XL01", "XL02"])
    decisions = _play(e, "XL10")
    chooses = [d for d in decisions if d["kind"] == "choose_cards"]
    assert len(chooses) == 1
    assert [o["name"] for o in chooses[0]["options"]] == ["試験対象獣"]  # 上1枚だけ
    assert e.s.cards[top].zone == "hand"
    assert e.s.cards[second].zone == "deck"
    assert len(_pub(e, "reveal", top)) == 1   # ask 再入でも公開記録は重複しない


def test_a_sequential_total_limit_path(lr):
    e, (top, second, _), _ = _setup(lr, "XL11", ["XL01", "XL01", "XL02"])
    _play(e, "XL11")
    assert e.s.cards[top].zone == "hand"
    assert e.s.cards[second].zone == "deck"   # 逐次選択でもプールは上1枚
    assert len(_pub(e, "reveal", top)) == 1

    e2, (top2, second2, _), _ = _setup(lr, "XL11", ["XL01", "XL01", "XL02"],
                                       source=False)
    _play(e2, "XL11")
    assert e2.s.cards[top2].zone == "hand"
    assert e2.s.cards[second2].zone == "hand"   # 無ければ通常どおり両方選べる


def test_a_look_count_all_binding(lr):
    e, tops, _ = _setup(lr, "XL24", ["XL02", "XL01", "XL01"])
    _play(e, "XL24")
    assert _zone_defns(e, "hand", 0) == ["XL02"]   # 束縛形も上1枚だけ
    assert len(_pub(e, "reveal", tops[0])) == 1

    e2, _, _ = _setup(lr, "XL24", ["XL02", "XL01", "XL01"], source=False)
    _play(e2, "XL24")
    assert sorted(_zone_defns(e2, "hand", 0)) == ["XL01", "XL01", "XL02"]


# --- B. mekurade ----------------------------------------------------------

def test_b_mekurade(lr):
    e, (top, second, _), _ = _setup(lr, "XL12", ["XL02", "XL01", "XL01"])
    _play(e, "XL12")
    assert "XL01" not in _zone_defns(e, "bz", 0)    # 2枚目以降は出せない
    assert e.s.zones["deck"][0][0] == second
    assert e.s.zones["deck"][0][-1] == top          # 残り（上1枚）は下に置く後続が続行
    assert len(_pub(e, "reveal", top)) == 1
    assert _pub(e, "look") == []

    e2, (top2, second2, _), _ = _setup(lr, "XL12", ["XL02", "XL01", "XL01"],
                                       source=False)
    _play(e2, "XL12")
    assert e2.s.cards[second2].zone == "bz"         # 無ければ通常どおり出せる
    assert len(_pub(e2, "look")) == 3


def test_b_mekurade_top_matches(lr):
    e, (top, second, _), _ = _setup(lr, "XL12", ["XL01", "XL01", "XL02"])
    _play(e, "XL12")
    assert e.s.cards[top].zone == "bz"
    assert e.s.cards[second].zone == "deck"
    assert len(_pub(e, "reveal", top)) == 1


# --- C. yobinion ----------------------------------------------------------

def test_c_yobinion(lr):
    e, (top, second), _ = _setup(lr, "XL13", ["XL02", "XL01"], mana=5)
    _play(e, "XL13")
    assert "XL01" not in _zone_defns(e, "bz", 0)    # 走査は上1枚で打ち切り
    assert e.s.zones["deck"][0][0] == second
    assert e.s.zones["deck"][0][-1] == top          # 残りは下に置く後続が続行
    assert len(_pub(e, "reveal", top)) == 1

    e2, _, _ = _setup(lr, "XL13", ["XL02", "XL01"], mana=5, source=False)
    _play(e2, "XL13")
    assert "XL01" in _zone_defns(e2, "bz", 0)


# --- D. reveal_until ------------------------------------------------------

def test_d_reveal_until(lr):
    e, (top, second, _), _ = _setup(lr, "XL14", ["XL02", "XL01", "XL02"])
    _play(e, "XL14")
    assert "XL01" not in _zone_defns(e, "hand", 0)
    assert e.s.cards[top].zone == "graveyard"       # rest 束縛は上1枚
    assert e.s.zones["deck"][0][0] == second
    assert len(_pub(e, "reveal", top)) == 1
    assert _pub(e, "reveal", second) == []

    e2, (top2, second2, _), _ = _setup(lr, "XL14", ["XL02", "XL01", "XL02"],
                                       source=False)
    _play(e2, "XL14")
    assert e2.s.cards[second2].zone == "hand"
    assert e2.s.cards[top2].zone == "graveyard"


def test_d_reveal_until_same_name(lr):
    e, (top, second, _), _ = _setup(lr, "XL25", ["XL01", "XL01", "XL02"])
    _play(e, "XL25")
    assert "XL01" not in _zone_defns(e, "hand", 0)  # 1枚では同名2枚に届かない
    assert e.s.cards[top].zone == "graveyard"
    assert e.s.zones["deck"][0][0] == second

    e2, (top2, second2, _), _ = _setup(lr, "XL25", ["XL01", "XL01", "XL02"],
                                       source=False)
    _play(e2, "XL25")
    assert e2.s.cards[top2].zone == "hand"
    assert e2.s.cards[second2].zone == "hand"


# --- E. gachinko（恒等） ---------------------------------------------------

def test_e_gachinko_identity(lr):
    results = []
    for source in (True, False):
        e, (top0,), (top1,) = _setup(lr, "XL15", ["XL01"], source=source,
                                     p1_deck=["XL02"])
        _play(e, "XL15")
        results.append((
            [(r["kind"], r.get("defn")) for r in _pub(e, "reveal")],
            e.s.zones["deck"][0][-1] == top0,   # 見せた札は一番下へ
            e.s.zones["deck"][1][-1] == top1,
            e.s.zones["deck"][0][0] != top0,
            e.s.zones["deck"][1][0] != top1,
        ))
    assert results[0] == results[1]   # 曲通風があっても無くても同一（恒等）
    assert len(results[0][0]) == 2    # 両者の上1枚を1回ずつ公開


# --- F. デッキ進化 ---------------------------------------------------------

def test_f_deck_evolution(lr):
    e, (top, second, _), _ = _setup(lr, "XL16", ["XL02", "XL01", "XL02"], mana=4)
    _play(e, "XL16")
    assert "XL16" in _zone_defns(e, "hand", 0)      # めくりは上1枚（呪文）で進化できない
    assert e.s.cards[top].zone == "graveyard"       # rest_to はその1枚に対して続行
    assert e.s.zones["deck"][0][0] == second
    assert len(_pub(e, "reveal", top)) == 1
    assert _pub(e, "reveal", second) == []

    e2, (top2, second2, third2), _ = _setup(lr, "XL16", ["XL02", "XL01", "XL02"],
                                            mana=4, source=False)
    _play(e2, "XL16")
    assert "XL16" in _zone_defns(e2, "bz", 0)
    assert e2.s.cards[second2].zone == "bz"         # 進化元として下に重なる
    assert e2.s.cards[top2].zone == "graveyard"
    assert e2.s.cards[third2].zone == "graveyard"


def test_f_deck_evolution_top_matches(lr):
    e, (top, second, _), _ = _setup(lr, "XL16", ["XL01", "XL01", "XL02"], mana=4)
    _play(e, "XL16")
    assert "XL16" in _zone_defns(e, "bz", 0)
    assert e.s.cards[top].zone == "bz"
    assert e.s.cards[second].zone == "deck"         # 2枚目はめくらない
    assert _zone_defns(e, "graveyard", 0) == []


def test_f_blind_and_stack_all_unaffected(lr):
    e, (top, _, _), _ = _setup(lr, "XL17", ["XL02", "XL01", "XL01"], mana=4)
    _play(e, "XL17")
    assert "XL17" in _zone_defns(e, "bz", 0)         # blind は裏向きなので対象外
    assert e.s.cards[top].zone == "bz"
    assert _pub(e, "reveal", top) == []

    e2, (top2, second2, _), _ = _setup(lr, "XL18", ["XL02", "XL01", "XL01"], mana=4)
    _play(e2, "XL18")
    assert "XL18" in _zone_defns(e2, "bz", 0)        # stack_all も対象外
    assert e2.s.cards[top2].zone == "bz"
    assert e2.s.cards[second2].zone == "bz"
    assert _pub(e2, "reveal") == []


# --- G. look 無し山札サーチ -------------------------------------------------

def test_g_search(lr):
    e, (top, second, _), _ = _setup(lr, "XL19", ["XL02", "XL01", "XL01"])
    _play(e, "XL19")
    assert "XL01" not in _zone_defns(e, "hand", 0)  # サーチは上1枚に切り詰め
    assert e.s.cards[second].zone == "deck"
    assert len(_pub(e, "reveal", top)) == 1
    assert _pub(e, "shuffle")                       # 後続のシャッフルは続行

    e2, _, _ = _setup(lr, "XL19", ["XL02", "XL01", "XL01"], source=False)
    _play(e2, "XL19")
    assert "XL01" in _zone_defns(e2, "hand", 0)


def test_g_search_top_matches(lr):
    e, (top, second, _), _ = _setup(lr, "XL19", ["XL01", "XL01", "XL02"])
    decisions = _play(e, "XL19")
    chooses = [d for d in decisions if d["kind"] == "choose_cards"]
    assert len(chooses) == 1
    # 表向きになった上1枚だけが候補で、名前も見える
    assert [o["name"] for o in chooses[0]["options"]] == ["試験対象獣"]
    assert e.s.cards[top].zone == "hand"
    assert e.s.cards[second].zone == "deck"
    assert len(_pub(e, "reveal", top)) == 1


def test_g_excluded_shapes(lr):
    # filter 無し: 見ていない選択と区別できないため対象外（公開記録も無い）
    e, (top, _, _), _ = _setup(lr, "XL26", ["XL02", "XL01", "XL01"])
    _play(e, "XL26")
    assert e.s.cards[top].zone == "hand"
    assert _pub(e, "reveal") == []

    # count: all: 条件に合うすべてを束縛／移動する形は対象外
    e2, _, _ = _setup(lr, "XL27", ["XL02", "XL01", "XL01"])
    _play(e2, "XL27")
    assert "XL01" in _zone_defns(e2, "hand", 0)
    assert _pub(e2, "reveal") == []

    # chooser: random: 見ないで選ぶ形は対象外
    e3, _, _ = _setup(lr, "XL28", ["XL02", "XL01", "XL01"])
    _play(e3, "XL28")
    assert _zone_defns(e3, "hand", 0)   # 何かクリーチャーを引く
    assert _pub(e3, "reveal") == []


def test_g_opponent_searches_own_deck(lr):
    # owner: opp・chooser: opp（相手が自身の山札を探す）は主形。発生源は自分側
    e = setup(lr, {"hand": ["XL29"], "mana": ["XL02"], "bz": ["XL00"]},
              {"deck": ["XL02", "XL01"]})
    top, second = _arrange_deck(e, 1, ["XL02", "XL01"])
    _play(e, "XL29")
    assert "XL01" not in _zone_defns(e, "hand", 1)
    assert e.s.cards[second].zone == "deck"
    assert len(_pub(e, "reveal", top)) == 1


# --- H. choose reveal ------------------------------------------------------

def test_h_choose_reveal_binding(lr):
    e, tops, _ = _setup(lr, "XL20", ["XL02", "XL01", "XL01"])
    _play(e, "XL20")
    assert _zone_defns(e, "hand", 0) == ["XL02"]    # 束縛は上1枚そのもの
    assert len(_pub(e, "reveal", tops[0])) == 1    # 公開記録は二重にならない
    assert _pub(e, "reveal", tops[1]) == []

    e2, tops2, _ = _setup(lr, "XL20", ["XL02", "XL01", "XL01"], source=False)
    _play(e2, "XL20")
    assert sorted(_zone_defns(e2, "hand", 0)) == ["XL01", "XL01", "XL02"]
    assert len(_pub(e2, "reveal")) == 3


def test_h_choose_reveal_search(lr):
    e, (top, second, _), _ = _setup(lr, "XL21", ["XL02", "XL01", "XL01"])
    _play(e, "XL21")
    assert "XL01" not in _zone_defns(e, "hand", 0)
    assert len(_pub(e, "reveal", top)) == 1

    e2, (top2, second2, _), _ = _setup(lr, "XL21", ["XL01", "XL01", "XL02"])
    _play(e2, "XL21")
    assert e2.s.cards[top2].zone == "hand"          # 選択札は上1枚そのもの
    assert e2.s.cards[second2].zone == "deck"
    assert len(_pub(e2, "reveal", top2)) == 1       # 公開記録は1回だけ


def test_h_choose_reveal_from_bottom(lr):
    # 下から見る／表向きにする形も、上1枚の表向きに置換される
    e, tops, _ = _setup(lr, "XL30", ["XL02", "XL01", "XL01"])
    _play(e, "XL30")
    assert _zone_defns(e, "hand", 0) == ["XL02"]    # 下の札ではなく上1枚
    assert len(_pub(e, "reveal", tops[0])) == 1


# --- 対象外・境界 -----------------------------------------------------------

def test_own_deck_unaffected_and_multiple_copies(lr):
    # 自分側にだけ曲通風があっても、自分の山札を見る分には効かない
    e, (top, second, _), _ = _setup(lr, "XL19", ["XL02", "XL01", "XL01"],
                                    source=False, p0_bz=["XL00"])
    _play(e, "XL19")
    assert e.s.cards[second].zone == "hand"
    assert _pub(e, "reveal") == []

    # 相手側に複数枚あっても冪等（公開記録は1回）
    e2 = setup(lr, {"hand": ["XL19"], "mana": ["XL02"],
                    "deck": ["XL02", "XL01"]},
               {"bz": ["XL00", "XL00"]})
    top2, _second2 = _arrange_deck(e2, 0, ["XL02", "XL01"])
    _play(e2, "XL19")
    assert "XL01" not in _zone_defns(e2, "hand", 0)
    assert len(_pub(e2, "reveal", top2)) == 1


def test_sealed_source_unaffected(lr):
    e, (top, second, _), _ = _setup(lr, "XL19", ["XL02", "XL01", "XL01"])
    src = next(c for c in e.bz_tops(1) if e.s.cards[c].defn == "XL00")
    seal = e.s.zones["deck"][1][-1]
    e._raw_move(seal, "bz", controller=1)
    e.s.cards[seal].top_of = src
    e.s.cards[seal].seal_of = src
    e.s.cards[src].seals = [seal]
    assert e.abilities(src, "static") == []         # 封印時は能力が空
    _play(e, "XL19")
    assert e.s.cards[second].zone == "hand"         # 封印中は効かない
    assert _pub(e, "reveal") == []


def test_looking_at_opponents_deck_unaffected(lr):
    # owner: opp・chooser: you（自分が相手の山札を見る形）は対象外
    e, _, (top1, second1, _) = _setup(lr, "XL22", ["XL02"],
                                      p1_deck=["XL02", "XL01", "XL01"])
    _play(e, "XL22")
    assert e.s.cards[second1].zone == "hand"
    assert _pub(e, "reveal") == []


def test_real_card_in_bz_applies(lr):
    e = setup(lr, {"hand": ["XL19"], "mana": ["XL02"],
                   "deck": ["XL02", "XL01"]},
              {"bz": ["dm26ex2-056"]})
    top, second = _arrange_deck(e, 0, ["XL02", "XL01"])
    _play(e, "XL19")
    assert "XL01" not in _zone_defns(e, "hand", 0)
    assert e.s.cards[second].zone == "deck"
    assert len(_pub(e, "reveal", top)) == 1


def test_deck_zero_and_one(lr):
    # 山札1枚: その1枚を公開して続行
    e = setup(lr, {"hand": ["XL19"], "mana": ["XL02"], "deck": ["XL01"]},
              {"bz": ["XL00"]}, deck_left=[1, None])
    assert len(e.s.zones["deck"][0]) == 1
    only = e.s.zones["deck"][0][0]
    _play(e, "XL19", allow_end=True)   # 山札が空になりゲームが終わる場合がある
    assert e.s.cards[only].zone == "hand"
    assert len(_pub(e, "reveal", only)) == 1

    # 山札0枚: 何も起きない（select 直呼びで境界を確認。実ゲームでは山札切れ敗北）
    e2, _, _ = _setup(lr, "XL19", ["XL02", "XL01"])
    e2.s.zones["deck"][0] = []
    before = len(e2.s.pub)
    cids, d = e2.select({}, {"zone": "deck", "owner": "you",
                             "filter": {"types": ["creature"]}, "count": 1},
                        {"you": 0, "vars": {}})
    assert (cids, d) == ([], None)
    assert len(e2.s.pub) == before
