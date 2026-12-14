# -*- coding: utf-8 -*-
"""第895弾: illustrator_filter（イラストレーター名での絞り込み）— 新規語彙。

選定（rejects 627件を再センサス。統合作業ブランチ、HEAD 6183b3cf 基点）:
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
- trigger_negation (1) / effect_negation (1) / cancel_spell_effect_on_cast (1):
  negate 系は非均一のため見送り継続。
- shield_deck_swap (1): ゾーン交換の新 op が要るため見送り。
- enters_replacement (1): 超次元条項を含むため範囲外。
- wd_field (1): WDフィールドの反転機構のため見送り継続。
- cast_via_named (1): 詠唱経路の記録が要るため見送り。
- double_power (1): 第2条項が他カードのテキスト改変のため見送り。
- battle_power_external_count (1): 実在のチャンネル登録者数のため再現不可。
- janken_text_filter (1): ジャンケンはガチンコ・ジャッジのみ解禁の方針のため見送り。
- illustrator_filter (pure 1) を選択。dmex03-023「松本大大大先生」。
  第894弾で「候補として残す」とされたもの。

結論（新規語彙）:
- フィルタキー `"illustrator"`（defs FILTER_KEYS に追加。文字列かその非空リスト。
  完全一致。符号の列挙は無い）。
- 判定は selectors.filter_match: 定義に `illustrator:` の明記があればそれ
  （プロト札など）、無ければ cardstore.illustrator_map()（data/cards/raw/
  by_product/*.jsonl を遅延読込してキャッシュ。全 converted / rejects
  ID を網羅）で補う。写像に無い ID は一致しない。
- CardDef / Face に `illustrator: str | None` を追加（_load_face が読む）。
  schema.py の面項目にも "illustrator" を追加し、card.schema.json を再生成
  （差分は "illustrator": {} の 5 行のみ。第893弾と同形）。
- 新規 state フィールドなし。Rust は従来どおり stale（filter_match の
  Rust 側は未対応。test_rust_schema_sync は Card/GameState のフィールド
  しか見ないため影響なし）。
- 第893弾の rarity_filter と同じ写像パターン: illustrator の全カード分データは
  by_product jsonl に既にあり（23,671 行）、実行時マップで載せるため
  converted.yaml への移行は不要。CardDef の任意項目でプロト札のテストも可能。
- dmex03-023 の軽減形は dm21-051 の確立形（static {affects: {owner: you,
  zone: hand, filter: {types: [creature], ...}}, mod: {cost: -1, cost_min: N}}）。
  「してもよい」は dm21-051 の注記どおり常在型として登録する（エンジンの
  コスト計算は任意適用を区別しない）。下限は公式文「コストは０以下にならない」
  より cost_min: 0（dm24bd2-016 の cost_min: 1 は既知のデータ債務で真似しない）。
- proto T1919（イラストレーター呪文型）/ T1920（イラストレーター軽減型）/
  T1921（松本型）/ T1922（広岡型）/ T1923（無記名型）/ T1924（松本コスト１型）。
  次の番号: パイロット896 / プロト T1925。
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

MATSU = "Shigenobu Matsumoto"
HIROOKA = "Masaki Hirooka"

SPELL_1919 = [{
    "op": "move",
    "select": {"zone": ["bz", "mana"], "owner": "any",
               "filter": {"illustrator": MATSU}, "count": "all"},
    "to": "hand", "reason": "return",
}]

FORM_1919 = {
    "id": "T1919", "name": "試験・イラストレーター呪文型",
    "types": ["spell"], "civs": ["water"], "cost": 4,
    "text": ("バトルゾーンとマナゾーンにあるイラストレーター名が"
             "Shigenobu Matsumotoのクリーチャーをすべて、持ち主の手札に"
             "戻す。（第895弾）"),
    "spell": copy.deepcopy(SPELL_1919),
}

FORM_1920 = {
    "id": "T1920", "name": "試験・イラストレーター軽減型",
    "types": ["creature"], "civs": ["fire"],
    "cost": 4, "power": 3000, "races": ["ヒューマノイド"], "mana": 1,
    "abilities": [{
        "kind": "static",
        "affects": {"owner": "you", "zone": "hand",
                    "filter": {"types": ["creature"],
                               "illustrator": MATSU}},
        "mod": {"cost": -1, "cost_min": 0},
    }],
    "text": ("自分の、イラストレーター名がShigenobu Matsumotoのクリーチャーの"
             "召喚コストを１少なくしてもよい。ただし、コストは０以下にならない。"
             "（第895弾）"),
}


def _plain(did, name, illustrator, cost, power):
    f = {"id": did, "name": name, "types": ["creature"],
         "civs": ["fire"], "cost": cost, "power": power,
         "races": ["テスト"], "text": ""}
    if illustrator is not None:
        f["illustrator"] = illustrator
    return f


FORM_1921 = _plain("T1921", "試験・松本型", MATSU, 3, 3000)
FORM_1922 = _plain("T1922", "試験・広岡型", HIROOKA, 3, 3000)
FORM_1923 = _plain("T1923", "試験・無記名型", None, 3, 3000)
FORM_1924 = _plain("T1924", "試験・松本コスト１型", MATSU, 1, 1000)

FORMS = {"T1919": FORM_1919, "T1920": FORM_1920, "T1921": FORM_1921,
         "T1922": FORM_1922, "T1923": FORM_1923, "T1924": FORM_1924}


def _zone_defns(e, zone, p):
    # bz は共有ゾーンのためコントローラーで絞る（第891弾の _bz と同じ）。
    if zone == "bz":
        return sorted(e.s.cards[c].defn for c in e.zlist(zone, p)
                      if e.s.cards[c].controller == p)
    return sorted(e.s.cards[c].defn for c in e.zlist(zone, p))


def _cid(e, defn):
    return next(i for i, c in enumerate(e.s.cards) if c.defn == defn)


def _play_spell(e, pid, limit=500):
    """手札の呪文 pid を main で唱えて解決後の決定で止める（第893弾の _play と同型）。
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


# ---------- 形 ----------

def test_pilot895_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot895_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot895_form_matches_json_schema():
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


def test_pilot895_bad_illustrator_rejected():
    bad = copy.deepcopy(FORM_1919)
    bad["spell"][0]["select"]["filter"]["illustrator"] = []
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1919)
    bad["spell"][0]["select"]["filter"]["illustrator"] = 5
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1919)
    bad["spell"][0]["select"]["filter"]["illustrator"] = [""]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1919)
    bad["spell"][0]["select"]["filter"]["illustrator"] = ""
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1921)
    bad["illustrator"] = ""
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1921)
    bad["illustrator"] = 5
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot895_spell_returns_only_matsumoto(rules):
    """松本型だけが bz・マナから手札に戻り、広岡型・無記名型は残る。"""
    e = setup(rules, {"hand": ["T1919"], "mana": ["T1919"] * 4 + ["T1922"],
                      "bz": ["T1921", "T1923"]},
              {}, seed=895)
    _play_spell(e, "T1919")
    assert _zone_defns(e, "hand", 0) == ["T1921"]
    assert _zone_defns(e, "bz", 0) == ["T1923"]
    assert _zone_defns(e, "mana", 0) == ["T1919"] * 4 + ["T1922"]
    assert _zone_defns(e, "graveyard", 0) == ["T1919"]


def test_pilot895_filter_match_explicit_and_map(rules):
    """定義の illustrator 明記（プロト札）と by_product 写像（実カード）の両方で照合する。
    illustrator の無い札は一致しない。"""
    e = setup(rules, {"bz": ["T1921", "T1922", "T1923", "T001", "dm01-001", "dm01-027"]},
              {}, seed=895)
    by_defn = {e.s.cards[c].defn: c for c in e.zlist("bz", 0)}
    assert e.filter_match(by_defn["T1921"], {"illustrator": MATSU})
    assert e.filter_match(by_defn["T1921"],
                          {"illustrator": [MATSU, HIROOKA]})
    assert not e.filter_match(by_defn["T1921"], {"illustrator": HIROOKA})
    assert e.filter_match(by_defn["T1922"], {"illustrator": HIROOKA})
    assert not e.filter_match(by_defn["T1922"], {"illustrator": MATSU})
    assert not e.filter_match(by_defn["T1923"], {"illustrator": MATSU})
    assert not e.filter_match(by_defn["T001"], {"illustrator": MATSU})
    # 実カードは写像で補う（dm01-001 は D-Suzuki、dm01-027 は Yusaku Nakaaki）。
    assert e.filter_match(by_defn["dm01-001"], {"illustrator": "D-Suzuki"})
    assert not e.filter_match(by_defn["dm01-001"], {"illustrator": MATSU})
    assert e.filter_match(by_defn["dm01-027"],
                          {"illustrator": "Yusaku Nakaaki"})
    assert not e.filter_match(by_defn["dm01-027"],
                              {"illustrator": ["D-Suzuki", MATSU]})


def test_pilot895_cost_reduction_applies(rules):
    """T1920 が bz にあれば、手札の松本型だけ召喚コストが１少なくなる。
    下限 0 で止まる。"""
    e = setup(rules, {"bz": ["T1920"],
                      "hand": ["T1921", "T1922", "T1923", "T1924"]},
              {}, seed=895)
    assert e.chars_ro(_cid(e, "T1921"))["pay_cost"] == 2
    assert e.chars_ro(_cid(e, "T1922"))["pay_cost"] == 3
    assert e.chars_ro(_cid(e, "T1923"))["pay_cost"] == 3
    assert e.chars_ro(_cid(e, "T1924"))["pay_cost"] == 0


def test_pilot895_cost_reduction_without_source(rules):
    """T1920 が無ければ軽減は働かない（対照）。"""
    e = setup(rules, {"hand": ["T1921", "T1924"]}, {}, seed=895)
    assert e.chars_ro(_cid(e, "T1921"))["pay_cost"] == 3
    assert e.chars_ro(_cid(e, "T1924"))["pay_cost"] == 1
