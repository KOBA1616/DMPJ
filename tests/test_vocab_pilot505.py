"""語彙パイロット第505弾:
evolve_from_self_cost_reduce（このクリーチャー
から進化するクリーチャーのコストを少なくする、
pure 2件全件）— mod evo_reduce（第234弾）＋
filter 形の小拡張（defs/schema/エンジン）。

「このクリーチャーから進化するクリーチャーの
コストを少なくする」は第234弾の mod evo_reduce
{amount, min?} で確立済みだが、ハトメラルの
「水のクリーチャー」にだけ効く形は表せなかった。
本弾で evo_reduce に filter（進化する側への
条件）を追加する:

- defs.py Checker.mod: evo_reduce の filter を
  filter として検証する。
- schema.py / card.schema.json: evo_reduce の
  properties に filter を追加（生成し直し。
  差分はその3行のみ）。
- core.py chars: filter つき evo_reduce は合計に
  入れず、内訳を ch["evo_gated"] に
  [amount, filter, min] で積む（sac_gated と同型）。
- turn.py _evo_base_reduced: 進化する側のカードが
  filter に合う進化元についてだけ gated 分を
  軽減する（見積り経路では従来どおり必要数ぶん
  大きい順に数える）。
- Rust: evo_reduce を持つ札は従来から
  rustcore の plain 判定を通らず Python 経路で
  動く（dmex16-014 の先例）。verified_engine の
  スタンプは本弾の開始時点で既に stale で、
  本弾では再記録しない。

他条項:
- ハトメラルのジャストダイバーは partial の
  誘発形（modify deny [be_chosen, be_attacked] /
  until_next_own_turn_start）。partial では
  同じ誘発が2重に書かれていたため1件に畳んだ。
  evo_reduce は超魂Xの付与分なので choukon: true。
- コッコの evo_reduce は無条件形 {amount: 2}。
  「バトルに勝った時、そのクリーチャーと
  バトルさせる」は force_battle {a: {ref: self},
  b: …} の確立形（partial の battle_substitute は
  単体 op では印のみで実バトルが起きない）。
  こちらは超魂Xの付与分で choukon: true
  （partial 由来）。

対象は pure 2件全件:
- dm25ex1-058 ハトメラル（水 / コスト3 /
  パワー2000 / サイバーロード, フュージョナー、
  proto T1369 型、alias 無し）
- dm25ex3-049 コッコ・超魂・ルピア（火 /
  コスト3 / パワー3000 / アーマード・
  ファイアー・バード, フュージョナー、
  proto T1370 型、alias dm25rp1-041 は
  独立した rejects 行なし）
対象・alias とも real.yaml / real_akashic.yaml /
real_vocab.yaml / real_zone.yaml / proto.yaml /
converted.yaml のいずれにも未登録（選定段階で
実測。canon は両件とも自身と一致することも
確認済み）。

センサス（rejects 1,765件）: pure 1,619件 /
multi 128件 / 空 gaps 18件。

注意: conftest を import すると
DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import json
import os

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import proto_card  # noqa: E402

TABLES = load_tables()

FORM_HATOMERARU = {
    "id": "dm25ex1-058", "name": "ハトメラル",
    "types": ["creature"], "civs": ["water"],
    "cost": 3, "power": 2000,
    "races": ["サイバーロード", "フュージョナー"],
    "mana": 1,
    "text": ("ジャストダイバー（このクリーチャーが出た時、次の自分のターンのはじめまで、このクリーチャーは相手に選ばれず、攻撃されない）\n"
             "超魂X（これがクリーチャーの下にあれば、そのクリーチャーにも以下の能力を与える）\n"
             "このクリーチャーから進化する水のクリーチャーの召喚コストを２少なくする。ただし、コストは０以下にはならない。"),
    "abilities": [
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "modify", "select": {"ref": "self"},
              "mod": {"deny": ["be_chosen", "be_attacked"]},
              "duration": "until_next_own_turn_start"}]},
        {"kind": "static", "choukon": True, "affects": "self",
         "mod": {"evo_reduce": {"amount": 2,
                                "filter": {"civs": ["water"]}}}}]}

FORM_KOKKO = {
    "id": "dm25ex3-049", "name": "コッコ・超魂・ルピア",
    "types": ["creature"], "civs": ["fire"],
    "cost": 3, "power": 3000,
    "races": ["アーマード・ファイアー・バード", "フュージョナー"],
    "mana": 1,
    "text": ("このクリーチャーから進化するクリーチャーのコストを２少なくする。ただし、コストは０以下にはならない。\n"
             "超魂X（これがクリーチャーの下にあれば、そのクリーチャーにも以下の能力を与える）\n"
             "各ターン、このクリーチャーがはじめてバトルに勝った時、相手のクリーチャーを１体選んでもよい。その選んだクリーチャーとこのクリーチャーをバトルさせる。"),
    "abilities": [
        {"kind": "static", "affects": "self",
         "mod": {"evo_reduce": {"amount": 2}}},
        {"kind": "trigger", "choukon": True, "first_time": True,
         "when": {"event": "battle_win", "subject": "self"},
         "effect": [
             {"op": "may", "body": [
                 {"op": "force_battle", "a": {"ref": "self"},
                  "b": {"zone": "bz", "owner": "opp",
                        "filter": {"types": ["creature"]},
                        "count": 1}}]}]}]}

FORMS = {"dm25ex1-058": FORM_HATOMERARU, "dm25ex3-049": FORM_KOKKO}
PROTO_OF = {"dm25ex1-058": "T1369", "dm25ex3-049": "T1370"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _zone_defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _cid(e, player, defn):
    return next(c for c in e.zlist("bz", player)
                if e.s.cards[c].defn == defn)


def _play(e, defn, max_steps=200):
    """defn を出し、支払いでタップしたマナの数を
    返す（場に出た瞬間に止めて観測する）。"""
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and f"play:{defn}" in keys:
            e.answer([keys.index(f"play:{defn}")])
        elif d["kind"] in ("choose_evo_source", "pay_mana",
                           "choose_cards"):
            e.answer(list(range(d["min"])))
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if defn in _zone_defns(e, "bz", 0):
            return sum(1 for c in e.zlist("mana", 0)
                       if e.s.cards[c].tapped)
    return None


def _main_keys(e, max_steps=30):
    for _ in range(max_steps):
        d = e.advance()
        assert d is not None
        if d["kind"] == "main":
            return [o["key"] for o in d["options"]]
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return []


# ---------- parse / validation ----------

def test_pilot505_proto_parse(rules):
    for cid, form in FORMS.items():
        c = proto_card(PROTO_OF[cid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "abilities"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[cid], k)
        d = rules.cards[PROTO_OF[cid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot505_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot505_forms_match_json_schema():
    """FORM は submit と同じ JSON スキーマ
    （card.schema.json, additionalProperties:
    False）を通ること。Checker.when は未知キー
    を黙って通すため、first_time を when の
    中に書く誤りを parse だけでは検出できない
    （第505弾: コッコの first_time を能力レベル
    へ移して修正）。"""
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    from pathlib import Path
    schema = json.loads(
        (Path(__file__).resolve().parents[1]
         / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in FORMS.values():
        errs = [e.message[:200] for e in
                v.iter_errors(copy.deepcopy(form))][:2]
        assert not errs, errs


def test_pilot505_invalid_forms():
    bad = copy.deepcopy(FORM_HATOMERARU)
    bad["abilities"][1]["mod"]["evo_reduce"]["filter"] = \
        {"bogus_key": True}
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_KOKKO)
    bad["abilities"][0]["mod"]["evo_reduce"]["amount"] = "two"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot505_hatomeraru_gated_reduce(rules):
    """ハトメラル型: evo_reduce は gated に積まれ、
    水の進化（T077・コスト3）は1マナで出せる。"""
    e = _build(rules,
               {"bz": ["T1369"], "hand": ["T077"],
                "mana": ["T010"]},
               {"deck": ["T001"] * 15})
    base = _cid(e, 0, "T1369")
    ch = e.chars_ro(base)
    assert ch["evo_reduce"] == 0
    assert ch["evo_gated"] == [[2, {"civs": ["water"]}, 0]]
    paid = _play(e, "T077")
    assert paid == 1
    assert "T077" in _zone_defns(e, "bz", 0)


def test_pilot505_hatomeraru_no_reduce_for_fire_evolution(rules):
    """ハトメラル型: 水のクリーチャーから進化
    できる火の進化（T281・コスト5）は軽減を
    受けず、マナ4枚では出せない。"""
    e = _build(rules,
               {"bz": ["T1369"], "hand": ["T281"],
                "mana": ["T005"] * 4},
               {"deck": ["T001"] * 15})
    keys = _main_keys(e)
    assert not any(k.startswith("play:T281") for k in keys)


def test_pilot505_kokko_unconditional_reduce(rules):
    """コッコ型: 無条件の evo_reduce 2。
    火の進化（T058・コスト6）は4マナで出せる。"""
    e = _build(rules,
               {"bz": ["T1370"], "hand": ["T058"],
                "mana": ["T005"] * 4},
               {"deck": ["T001"] * 15})
    base = _cid(e, 0, "T1370")
    assert e.chars_ro(base)["evo_reduce"] == 2
    paid = _play(e, "T058")
    assert paid == 4
    assert "T058" in _zone_defns(e, "bz", 0)


def test_pilot505_kokko_battle_win_force_battle(rules):
    """コッコ型: バトルに勝った時（タップした
    T001・パワー2000に勝つ）、相手の別の
    クリーチャー（T008・パワー1000）を選んで
    バトルさせ、破壊する。"""
    e = _build(rules,
               {"bz": ["T1370"], "deck": ["T001"] * 10},
               {"bz": ["T001", "T008"], "deck": ["T001"] * 15})
    for c in e.zlist("bz", 1):
        if e.s.cards[c].defn == "T001":
            e.s.cards[c].tapped = True
    attacked = {}
    for _ in range(1500):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        hit = [k for k in keys
               if k.startswith("attack:T1370:") and "T001" in k]
        if kind == "attack" and hit and not attacked:
            e.answer([keys.index(hit[0])])
            attacked["yes"] = True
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
        if attacked and "T008" in _zone_defns(e, "graveyard", 1):
            break
    assert attacked.get("yes")
    assert "T001" in _zone_defns(e, "graveyard", 1)
    assert "T008" in _zone_defns(e, "graveyard", 1)
    assert "T1370" in _zone_defns(e, "bz", 0)
