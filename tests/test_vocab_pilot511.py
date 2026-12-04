"""語彙パイロット第511弾:
kirifudash_revo（キリフダReVo、pure 2件の
うち1件）— via への kirifudash の追加
（defs / schema）。

gap 名 kirifudash_revo と partial の注記
「『キリフダッシュによって出た』ことを照合
する via が無い」は、出した方の印（via、
第149弾）の選択肢に kirifudash が無かった
ため:

- defs.py の VIAS に kirifudash を追加
  （when の via 検証と play_self の via
  検証はどちらも VIAS を見る）。schema.py
  は VIAS から when.via の enum を生成する
  ため再生成のみ（差分は1行）。
- モンキッドR のキリフダッシュ（第11弾の
  確立形: zone: hand の attack_end 誘発＋
  play_self）に via: kirifudash を付け、
  キリフダReVo は when {event: move,
  subject: self, to: bz, via: kirifudash}
  の誘発で表す。効果の「相手のクリーチャー
  をすべて、持ち主のマナゾーンに置く」は
  move {to: mana, reason: put} の確立形
  （dm22ex1-cho26 先例）。

対象は pure 2件のうち1件:
- dmrp16-020 スパダチ モンキッドR
  （自然 / コスト3 / パワー2000、
  proto T1381 型、alias promoy19-067 は
  独立 rejects 行なし）を登録する。
- dmrp16-011 スパダチ ケントナークR は
  差し戻し: キリフダReVo が「キリフダッシュ
  で出たターンの間、相手が出す時かわりに
  マナゾーンに置く」という出場の置換で、
  出場を置換する機構自体が未実装（登録済み
  カードに when {to: bz} の replace は0件。
  enters_replacement / entering_replacement
  の各 gap と同根）。rejects の行は元の
  行のまま残す。

対象とも real.yaml / real_vocab.yaml /
real_zone.yaml / proto.yaml / converted.yaml
のいずれにも未登録（選定段階で実測）。
text は公式行（by_product）に一致。

センサス（rejects 1,753件）: pure 1,607件 /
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

FORM_MONKID = {
    "id": "dmrp16-020", "name": "スパダチ モンキッドR",
    "types": ["creature"], "civs": ["nature"],
    "cost": 3, "power": 2000,
    "races": ["ジョーカーズ", "チーム切札"], "mana": 1,
    "text": ("キリフダッシュ [nn10]（自分のクリーチャーの攻撃の終わりに、そのクリーチャーがその攻撃中にシールドをブレイクしていれば、このクリーチャーを [nn10]支払って召喚してもよい）\n"
             "このクリーチャーがバトルゾーンに出た時、自分の山札の上から３枚を見る。その中からチーム切札を１枚、タップしてマナゾーンに置いてもよい。残りを好きな順序で山札の下に置く。\n"
             "キリフダReVo：このクリーチャーが「キリフダッシュ」能力によってバトルゾーンに出た時、相手のクリーチャーをすべて、持ち主のマナゾーンに置く。"),
    "abilities": [
        {"effect": [{"body": [{"civs": ["nature"], "cost": 10,
                               "op": "play_self", "via": "kirifudash"}],
                     "op": "may"}],
         "kind": "trigger", "optional": True,
         "when": {"broke": True, "event": "attack_end",
                  "subject": {"owner": "you"}},
         "zone": "hand"},
        {"effect": [
            {"as": "pile", "op": "choose",
             "select": {"count": "all", "from_top": 3, "look": True,
                        "owner": "you", "zone": "deck"}},
            {"as": "picked", "op": "choose",
             "select": {"count": 1,
                        "filter": {"race_has": "チーム切札"},
                        "ref": "pile", "up_to": True}},
            {"op": "move", "reason": "charge",
             "select": {"ref": "picked"}, "tapped": True, "to": "mana"},
            {"op": "move", "order": "choose", "position": "bottom",
             "reason": "put",
             "select": {"count": "all", "ref": "pile"}, "to": "deck"}],
         "kind": "trigger",
         "when": {"event": "move", "subject": "self", "to": "bz"}},
        {"effect": [{"op": "move", "reason": "put",
                     "select": {"count": "all",
                                "filter": {"types": ["creature"]},
                                "owner": "opp", "zone": "bz"},
                     "to": "mana"}],
         "kind": "trigger",
         "when": {"event": "move", "subject": "self", "to": "bz",
                  "via": "kirifudash"}}]}

FORMS = {"dmrp16-020": FORM_MONKID}
PROTO_OF = {"dmrp16-020": "T1381"}


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _build(rules, p0, p1):
    return scenario.build(rules, {"p0": p0, "p1": p1,
                                  "filler": "T001", "seed": 1,
                                  "deck_size": 20})


def _zone_defns(e, zone, player):
    return [e.s.cards[c].defn for c in e.zlist(zone, player)]


def _bz_defns(e, player):
    return [e.s.cards[c].defn for c in e.zlist("bz", 0)
            if e.s.cards[c].owner == player]


def _drive_attack(e, attacker_key, block=False, max_steps=300):
    """メインを pass して攻撃ステップへ進み、
    attacker_key で攻撃する。その後の決定は
    キリフダッシュの確認に yes、pay_mana は
    先頭、ブロックは block 引数どおりに答える。
    キリフダッシュの確認が出たかを返す。"""
    seen = False
    attacked = False
    for _ in range(max_steps):
        d = e.advance()
        if d is None or e.s.result is not None:
            break
        keys = [o["key"] for o in d["options"]]
        kind = d["kind"]
        if kind == "attack" and not attacked \
                and attacker_key in keys:
            e.answer([keys.index(attacker_key)])
            attacked = True
        elif "yes" in keys and "no" in keys:
            seen = True
            e.answer([keys.index("yes")])
        elif "no_block" in keys:
            e.answer([keys.index("no_block")] if not block
                     else [next(i for i, k in enumerate(keys)
                                if k != "no_block")])
        elif kind == "pay_mana":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if attacked and e.s.step in ("end",) :
            break
        if attacked and d["kind"] == "charge":
            break
    return seen


# ---------- parse / validation ----------

def test_pilot511_proto_parse(rules):
    for cid, form in FORMS.items():
        c = proto_card(PROTO_OF[cid])
        for k in ("name", "types", "civs", "cost", "power",
                  "races", "mana", "text", "abilities",
                  "keywords"):
            if k in form:
                assert c[k] == form[k], (PROTO_OF[cid], k)
        d = rules.cards[PROTO_OF[cid]]
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot511_forms_raw_parse():
    for form in FORMS.values():
        d = parse_card(copy.deepcopy(form), TABLES)
        assert d.abilities[-len(form["abilities"]):] == \
            form["abilities"]


def test_pilot511_forms_match_json_schema():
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


def test_pilot511_bad_via_forms():
    bad = copy.deepcopy(FORM_MONKID)
    bad["abilities"][0]["effect"][0]["body"][0]["via"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_MONKID)
    bad["abilities"][2]["when"]["via"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot511_revo_fires_on_kirifudash_entry(rules):
    """モンキッド型: 自分のクリーチャーが攻撃して
    ブレイクし、キリフダッシュで出たら、
    キリフダReVo で相手のクリーチャーすべてが
    持ち主のマナゾーンに置かれる。"""
    e = _build(rules,
               {"bz": ["T005"], "hand": ["T1381"],
                "mana": ["T001"] * 10},
               {"bz": ["T008", "T001"], "deck": ["T001"] * 15})
    seen = _drive_attack(e, "attack:T005:player")
    assert seen
    assert "T1381" in _bz_defns(e, 0)
    assert _bz_defns(e, 1) == []
    p1_mana = _zone_defns(e, "mana", 1)
    assert "T008" in p1_mana and "T001" in p1_mana


def test_pilot511_no_revo_without_kirifudash(rules):
    """モンキッド型: ブロックされてブレイク
    しなければ、キリフダッシュの確認自体が
    出ない（場にも出ない）。"""
    e = _build(rules,
               {"bz": ["T005"], "hand": ["T1381"],
                "mana": ["T001"] * 10},
               {"bz": ["T004"], "deck": ["T001"] * 15})
    seen = _drive_attack(e, "attack:T005:player", block=True)
    assert not seen
    assert "T1381" not in _bz_defns(e, 0)
