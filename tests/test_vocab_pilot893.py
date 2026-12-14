# -*- coding: utf-8 -*-
"""第893弾: rarity_filter（印刷レアリティでの絞り込み）— 新規語彙。

選定（rejects 630件を再センサス。統合作業ブランチ、HEAD d46f725d 基点）:
- 大半は範囲外: gr_summon 150、hyperdimensional_zone 113、aura 109、
  dragheart 45、hyperdimensional_summon 43、psychic_filter 28、
  out_of_game 23、duelist_link 20、outside_game 12、pandora_shift 4、
  reversal_strike_hyperdimensional 3、dragheart_equip 2、
  hyperdimensional_weapon 2、gr_evolution 1、gr_zone 1、
  psychic_chance 1、dragheart_from_hyperspatial 1、aura_filter 1、
  outside_game_pack 1、outside_game_music 1。
- victory_icon_filter / climax_dorongo は rejects から消滅済み。
- copy_abilities (2): 非均一（期間つき付与と常在型の取得）で見送り継続。
- master_j_tornado (2): 同一カード2行だが GR召喚3回を含むため範囲外で見送り。
- copy_creature (2) + copy_become (1): 「選んだクリーチャーになる」は特性コピー
  の新機構で、最小語彙ではないため見送り。
- king_cell (2): 新カードタイプ＋合体召喚で見送り。
- venue_reference (2): partial null・text 空でデータ欠落のため見送り。
- ignore_spell_effects + infinite_cost_power (2行、多重): partial null・名前無しで
  ムゲンクライムと無視条項の複合のため見送り。
- ore_evolution (1): 物理ギミックで再現不可のため見送り。
- look_replacement (1): 見るイベント自体がエンジンに無く見送り。
- multicolor_mana_buso (1): ドラグハート条項を含むため範囲外で見送り。
- soul_evolution (1): ソウル共有の進化照合は別機構のため見送り。
- mugon_gate_period (1): 代替コスト＋多ゾーン参照で重いため見送り。
- trigger_negation (1) / effect_negation (1) / cancel_spell_effect_on_cast (1):
  negate 系は非均一のため見送り継続。
- shield_deck_swap (1): ゾーン交換の新 op が要るため見送り。
- enters_replacement (1): 超次元条項を含むため範囲外。
- wd_field (1): WDフィールドの反転機構のため見送り継続。
- illustrator_filter (1): rarity と同じくデータ模型の問題だが 1枚のみで見送り。
- rarity_filter (pure 2) を選択。dmex08-308「スパイク・スピーゲル」+
  dmx22b-136「レアリティ・レジスタンス」。

結論（新規語彙）:
- フィルタキー `"rarity"`（defs FILTER_KEYS に追加。文字列かその非空リスト。
  符号は RARITIES＝by_product の公式データにある 21 符号）。
- 判定は selectors.filter_match: 定義に `rarity:` の明記があればそれ
  （プロト札など）、無ければ cardstore.rarity_map()（data/cards/raw/
  by_product/*.jsonl を遅延読込してキャッシュ。全 converted / rejects
  ID を網羅）で補う。写像に無い ID は一致しない。
- CardDef / Face に `rarity: str | None` を追加（_load_face が読む）。
  schema.py の面項目にも "rarity" を追加し、card.schema.json を再生成
  （差分は "rarity": {} の 5 行のみ）。
- 新規 state フィールドなし。Rust は従来どおり stale（filter_match の
  Rust 側は未対応。test_rust_schema_sync は Card/GameState のフィールド
  しか見ないため影響なし）。
- 第892弾の却下を覆す新証拠: rarity の全カード分データは by_product
  jsonl に既にあり（23,671 行）、実行時マップで載せるため converted.yaml
  への移行は不要。CardDef の任意項目でプロト札のテストも可能。
- proto T1906（レアリティ呪文型）/ T1907（レアリティ対戦型）/
  T1908（SR型）/ T1909（VR型）/ T1910（C型）/ T1911（R型）。
  次の番号: パイロット894 / プロト T1912。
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

SPELL_1906 = [{
    "op": "move",
    "select": {"zone": ["bz", "mana"], "owner": "any",
               "filter": {"rarity": ["VR", "SR"]}, "count": "all"},
    "to": "hand", "reason": "return",
}]

FORM_1906 = {
    "id": "T1906", "name": "試験・レアリティ呪文型",
    "types": ["spell"], "civs": ["water"], "cost": 4,
    "text": ("バトルゾーンとマナゾーンにあるベリーレアとスーパーレアの"
             "カードをすべて、持ち主の手札に戻す。（第893弾）"),
    "spell": copy.deepcopy(SPELL_1906),
}

FORM_1907 = {
    "id": "T1907", "name": "試験・レアリティ対戦型",
    "types": ["creature"], "civs": ["water", "fire"],
    "cost": 3, "power": 3000, "races": ["テスト"], "rarity": "C",
    "text": ("スーパーレアのクリーチャーとバトル中、このクリーチャーの"
             "パワーを+9000する。（第893弾）"),
    "abilities": [{
        "kind": "static", "affects": "self",
        "mod": {"battle_power": {"amount": 9000,
                                 "opponent_filter": {"rarity": ["SR"]}}},
    }],
}


def _plain(did, name, rarity, power, blocker=False):
    f = {"id": did, "name": name, "types": ["creature"],
         "civs": ["fire"], "cost": 1, "power": power,
         "races": ["テスト"], "rarity": rarity, "text": ""}
    if blocker:
        f["keywords"] = ["blocker"]
    return f


FORM_1908 = _plain("T1908", "試験・SR型", "SR", 10000, blocker=True)
FORM_1909 = _plain("T1909", "試験・VR型", "VR", 1000)
FORM_1910 = _plain("T1910", "試験・C型", "C", 10000, blocker=True)
FORM_1911 = _plain("T1911", "試験・R型", "R", 1000)

FORMS = {"T1906": FORM_1906, "T1907": FORM_1907, "T1908": FORM_1908,
         "T1909": FORM_1909, "T1910": FORM_1910, "T1911": FORM_1911}


def _zone_defns(e, zone, p):
    # bz は共有ゾーンのためコントローラーで絞る（第891弾の _bz と同じ）。
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _play_spell(e, pid, limit=500):
    """手札の呪文 pid を main で唱えて解決後の決定で止める（第892弾の _play と同型）。
    charge は pass、pay_mana は先頭で支払う。唱えた後の main/attack で止める。"""
    played = False
    start_turn = e.s.turn
    for _ in range(limit):
        if played and e.s.turn != start_turn:
            return None
        d = e.advance()
        if d is None:
            return None
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "charge":
            e.answer([keys.index("pass")] if "pass" in keys
                     else list(range(d["min"])))
            continue
        if d["kind"] == "main" and f"play:{pid}" in keys and not played:
            played = True
            e.answer([keys.index(f"play:{pid}")])
            continue
        if d["kind"] == "pay_mana":
            e.answer([0])
            continue
        if played and d["kind"] in ("main", "attack"):
            return d
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d.get("min", 0) == 0:
            e.answer([])
        else:
            e.answer(list(range(d["min"])))
    raise AssertionError("spell did not settle")


def _drive_attack(e, attacker, block_with, limit=1500):
    """p0 の attacker でプレイヤーを攻撃し、p1 が block_with でブロックする。
    攻撃したターンの2つ先のターンまで進める（第364弾の作法を p0 攻撃用に反転）。"""
    state = {"attacked": False, "attack_turn": None}
    for _ in range(limit):
        if state["attacked"] and e.s.turn >= state["attack_turn"] + 2:
            break
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "attack":
            hit = [i for i, k in enumerate(keys)
                   if k == f"attack:{attacker}:player"]
            if hit and not state["attacked"]:
                state["attacked"] = True
                state["attack_turn"] = e.s.turn
                e.answer([hit[0]])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "block":
            hit = [i for i, k in enumerate(keys)
                   if block_with and k.startswith(f"bz:{block_with}:")]
            if hit:
                e.answer([hit[0]])
            elif "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return state


# ---------- 形 ----------

def test_pilot893_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot893_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot893_form_matches_json_schema():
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


def test_pilot893_bad_rarity_rejected():
    bad = copy.deepcopy(FORM_1906)
    bad["spell"][0]["select"]["filter"]["rarity"] = ["XX"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1906)
    bad["spell"][0]["select"]["filter"]["rarity"] = []
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1906)
    bad["spell"][0]["select"]["filter"]["rarity"] = 5
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1908)
    bad["rarity"] = "XX"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot893_spell_returns_only_vr_sr(rules):
    """VR/SR だけが bz・マナから手札に戻り、C/R は残る。"""
    e = setup(rules, {"hand": ["T1906"], "mana": ["T1906"] * 4 + ["T1909", "T1911"],
                      "bz": ["T1908", "T1910"]},
              {}, seed=893)
    _play_spell(e, "T1906")
    assert _zone_defns(e, "hand", 0) == ["T1908", "T1909"]
    assert _zone_defns(e, "bz", 0) == ["T1910"]
    assert _zone_defns(e, "mana", 0) == ["T1906"] * 4 + ["T1911"]
    assert _zone_defns(e, "graveyard", 0) == ["T1906"]


def test_pilot893_filter_match_explicit_and_map(rules):
    """定義の rarity 明記（プロト札）と by_product 写像（実カード）の両方で照合する。
    rarity の無い札は一致しない。"""
    e = setup(rules, {"bz": ["T1908", "T1910", "T001", "dm01-001", "dm01-027"]},
              {}, seed=893)
    by_defn = {e.s.cards[c].defn: c for c in e.zlist("bz", 0)}
    assert e.filter_match(by_defn["T1908"], {"rarity": ["SR"]})
    assert not e.filter_match(by_defn["T1908"], {"rarity": ["VR"]})
    assert e.filter_match(by_defn["T1910"], {"rarity": "C"})
    assert not e.filter_match(by_defn["T1910"], {"rarity": ["SR", "VR"]})
    assert not e.filter_match(by_defn["T001"], {"rarity": ["C"]})
    # 実カードは写像で補う（dm01-001 は VR、dm01-027 は R）。
    assert e.filter_match(by_defn["dm01-001"], {"rarity": ["VR"]})
    assert not e.filter_match(by_defn["dm01-001"], {"rarity": ["SR"]})
    assert e.filter_match(by_defn["dm01-027"], {"rarity": ["R"]})
    assert not e.filter_match(by_defn["dm01-027"], {"rarity": ["VR", "SR"]})


def test_pilot893_battle_vs_sr_wins(rules):
    """_battle_bonus: SR の相手には +9000、相手側には付かない。"""
    e = setup(rules, {"bz": ["T1907"]}, {"bz": ["T1908"]}, seed=893)
    att = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == "T1907")
    blk = next(c for c in e.zlist("bz", 1)
               if e.s.cards[c].defn == "T1908")
    assert e._battle_bonus(e.s.ref(att), attacking=True,
                           opponent=e.s.ref(blk)) == 9000
    assert e._battle_bonus(e.s.ref(blk), opponent=e.s.ref(att)) == 0


def test_pilot893_battle_vs_c_no_bonus(rules):
    """C の相手には +9000 が付かない。"""
    e = setup(rules, {"bz": ["T1907"]}, {"bz": ["T1910"]}, seed=893)
    att = next(c for c in e.zlist("bz", 0)
               if e.s.cards[c].defn == "T1907")
    opp = next(c for c in e.zlist("bz", 1)
               if e.s.cards[c].defn == "T1910")
    assert e._battle_bonus(e.s.ref(att), attacking=True,
                           opponent=e.s.ref(opp)) == 0
    assert e.chars(att)["power"] == 3000


def test_pilot893_full_battle_vs_sr(rules):
    """実バトル: T1907 が SR の T1908 にブロックされると勝ち残る。"""
    e = setup(rules, {"bz": ["T1907"]}, {"bz": ["T1908"]}, seed=893)
    st = _drive_attack(e, "T1907", block_with="T1908")
    assert st["attacked"]
    assert "T1908" in _zone_defns(e, "graveyard", 1)
    assert "T1907" in _zone_defns(e, "bz", 0)


def test_pilot893_full_battle_vs_c(rules):
    """実バトル: T1907 が C の T1910 にブロックされると負けて破壊される。"""
    e = setup(rules, {"bz": ["T1907"]}, {"bz": ["T1910"]}, seed=893)
    st = _drive_attack(e, "T1907", block_with="T1910")
    assert st["attacked"]
    assert "T1907" in _zone_defns(e, "graveyard", 0)
    assert "T1910" in _zone_defns(e, "bz", 1)
