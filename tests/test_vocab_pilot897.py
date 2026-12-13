# -*- coding: utf-8 -*-
"""語彙パイロット第897弾: copy_become（謎の存在 メモッタ）— 割り込み型の出場置換。

対象 dm25ex3-rp4002「謎の存在 メモッタ」（pure 1、alias dm25rp4-002）。
第896弾の op become で第2条項（自分のターンのはじめに→そのターンの終わり
まで）は書けるが、第1条項の「そのクリーチャーとして出る」（出場置換）は
別途検証が要るとされていた。本弾で検証し、割り込み型の出場置換として
実装する。

検証の結論（実装前に実測）:
- 出場置換を kind: replace + instead [move self → bz, become] で書くと、
  instead の move に理由を文字で書く必要があり、元の出場理由（summon /
  put / return 等）・unpaid・tapped が失われる。近似になるため採用しない。
- 割り込み型なら exact: 第146弾の `continue: true`（break の置換だけに
  書けた）を move の置換にも一般化し、instead は [become] だけにする。
  元の出場イベントはそのまま適用されるため理由・unpaid・tapped が保たれ、
  出場レコードの収集時には既にコピー中のためモデルの「出た時」誘発も発火
  する（「として出る」の公式挙動）。
- zone 宣言の問題: _replacement はバトルゾーン外の発生源を zone 宣言のある
  置換だけ諮るため、出場置換は出場元ゾーン（手札・墓地・山札・マナ・
  シールド）ごとに能力を分ける必要があった。これを continue 型の自己出場
  置換（when {event: move, to: bz, subject: self}、instead あり）に限り
  出場する瞬間のゾーンを問わず働くよう狭く例外化する。continue 無しの
  旧形（effect: のみの第111弾タップ出場など）は対象外で、従来どおり
  zone 宣言が要る（旧形を蘇らせない）。

選定（rejects 624件を再センサス。統合作業ブランチ、HEAD 8d9910a5 基点）:
大半は範囲外（gr_summon 150、hyperdimensional_zone 106、aura 109、
dragheart 45、hyperdimensional_summon 42、psychic_filter 27、out_of_game 23、
duelist_link 20、outside_game 12、pandora_shift 4 ほか）。victory_icon_filter /
climax_dorongo は消滅済み。却下継続: copy_abilities (2、非均一）、
master_j_tornado (2、GR含むため範囲外）、king_cell (2、新カードタイプ＋合体）、
venue_reference (2、データ欠落）、ignore_spell_effects＋infinite_cost_power
(2、多重・partial null）、ore_evolution (1、物理ギミック）、look_replacement (1、
見るイベント無し）、multicolor_mana_buso (1、ドラグハート含む）、soul_evolution
(1、別機構）、trigger_negation (1、取消機構無し）、shield_deck_swap (1、新 op）、
enters_replacement (1、超次元）、wd_field (1、反転機構）、cast_via_named (1、
経路記録）、climax_dorongo (1、ゴッド・リンク外し＋出場制限の複合）、
extra_turn_restriction (1、公式データに ??? を含むため正確に表せない）、
super_s_back (1、ドラグハート条項を含むため範囲外）、forbidden (1、禁断機構
そのもの）、puzzle (1、現実のパズル要素で表せない）。第896弾の後続候補
copy_become を選択。

proto T1931（メモッタ型）/T1932（モデルD：出た時ドロー）/T1933（モデルE：
素体パワー6000）/T1934（墓地呼出呪文）/T1935（モデルF：召喚によって出た時
ドロー）。判別役: T001（自然素体・フィラー）/T1930（水マナ役）。

注意: conftest を import すると DMSIM_SKIP_CONVERTED が復活するので
scenario.build を直接使う（第319弾以降の作法）。
"""
import copy
import json
import os
import pathlib

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

TABLES = load_tables()
ROOT = pathlib.Path(__file__).resolve().parent.parent

BECOME_897 = {
    "op": "become",
    "select": {"zone": "bz", "owner": "opp",
               "filter": {"types": ["creature"]}},
    "duration": "end_of_turn",
}

REPLACE_897 = {
    "kind": "replace",
    "optional": True,
    "continue": True,
    "when": {"event": "move", "to": "bz", "subject": "self"},
    "instead": [copy.deepcopy(BECOME_897)],
}

TRIGGER_897 = {
    "kind": "trigger",
    "when": {"event": "turn_start", "player": "you"},
    "effect": [{"op": "may", "body": [copy.deepcopy(BECOME_897)]}],
}

FORM_1931 = {
    "id": "T1931", "name": "試験・メモッタ型",
    "types": ["creature"], "civs": ["water"], "cost": 4, "power": 2000,
    "races": ["テスト"], "mana": 1, "keywords": ["s_trigger"],
    "abilities": [copy.deepcopy(REPLACE_897), copy.deepcopy(TRIGGER_897)],
    "text": ("このクリーチャーが出る時、相手のクリーチャーを１体選んでもよい。"
             "そうしたら、このクリーチャーはそのクリーチャーとして出る。このターン"
             "の終わりまで、このクリーチャーはその選んだクリーチャーである。自分の"
             "ターンのはじめに、相手のクリーチャーを１体選んでもよい。そうしたら、"
             "このターンの終わりまで、このクリーチャーはその選んだクリーチャーに"
             "なる。（第897弾）"),
}

FORM_1932 = {
    "id": "T1932", "name": "試験・モデルD",
    "types": ["creature"], "civs": ["fire"], "cost": 3, "power": 4000,
    "races": ["テスト"], "mana": 1,
    "abilities": [{
        "kind": "trigger",
        "when": {"event": "move", "to": "bz", "subject": "self"},
        "effect": [{"op": "draw", "count": 1}],
    }],
    "text": "このクリーチャーが出た時、カードを１枚引く。（第897弾）",
}

FORM_1933 = {
    "id": "T1933", "name": "試験・モデルE",
    "types": ["creature"], "civs": ["nature"], "cost": 2, "power": 6000,
    "races": ["テスト"], "mana": 1,
    "text": "",
}

FORM_1934 = {
    "id": "T1934", "name": "試験・墓地呼出",
    "types": ["spell"], "civs": ["water"], "cost": 2,
    "spell": [
        {"op": "choose",
         "select": {"zone": "graveyard", "owner": "you",
                    "filter": {"types": ["creature"]}, "count": 1},
         "as": "target"},
        {"op": "move", "select": {"ref": "target"},
         "to": "bz", "reason": "put"},
    ],
    "text": "自分の墓地からクリーチャーを１体選び、バトルゾーンに出す。（第897弾）",
}

FORM_1935 = {
    "id": "T1935", "name": "試験・モデルF",
    "types": ["creature"], "civs": ["light"], "cost": 3, "power": 3000,
    "races": ["テスト"], "mana": 1,
    "abilities": [{
        "kind": "trigger",
        "when": {"event": "move", "to": "bz", "subject": "self",
                 "reason": "summon"},
        "effect": [{"op": "draw", "count": 1}],
    }],
    "text": "このクリーチャーが召喚によって出た時、カードを１枚引く。（第897弾）",
}

FORMS = {"T1931": FORM_1931, "T1932": FORM_1932, "T1933": FORM_1933,
         "T1934": FORM_1934, "T1935": FORM_1935}


# ---------- 駆動 ----------

class _Plan:
    """決定への回答計画。repl: choose_replacement の回答列（"replace"/"decline"）、
    models: choose_cards で選ぶ defn 部分文字列の列、mays: yes_no の回答列。"""

    def __init__(self, repl=None, models=None, mays=None):
        self.repl = list(repl or [])
        self.models = list(models or [])
        self.mays = list(mays or [])
        self.seen = []


def _answer(e, plan, d):
    """決定 d に計画どおりに答える。"""
    plan.seen.append(d["kind"])
    keys = [o["key"] for o in d["options"]]
    k = d["kind"]
    if k == "pay_mana":
        e.answer([0])
    elif k == "choose_replacement":
        act = plan.repl.pop(0) if plan.repl else "decline"
        if act == "replace":
            e.answer([next(i for i, x in enumerate(keys)
                          if x.startswith("replace:"))])
        else:
            e.answer([keys.index("decline")])
    elif k == "choose_cards":
        sub = plan.models.pop(0) if plan.models else None
        if sub:
            hit = [i for i, x in enumerate(keys) if sub in x]
            assert hit, f"no {sub} option in {keys}"
            e.answer([hit[0]])
        else:
            e.answer(list(range(d.get("min", 0))))
    elif k == "yes_no":
        ans = plan.mays.pop(0) if plan.mays else True
        e.answer([keys.index("yes" if ans else "no")])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    else:
        e.answer(list(range(d.get("min", 0))))


def _play(e, plan, key, player=0, limit=900):
    """main で key を選んで解決し、解決後の main/attack/charge で止める。"""
    played = False
    for _ in range(limit):
        d = e.advance()
        if d is None:
            raise AssertionError("game ended before settle")
        keys = [o["key"] for o in d["options"]]
        if not played and d["kind"] == "main" and d["player"] == player \
                and key in keys:
            plan.seen.append("main")
            e.answer([keys.index(key)])
            played = True
            continue
        _answer(e, plan, d)
        if played and d["kind"] in ("main", "attack", "charge"):
            return
    raise AssertionError("settle not reached")


def _until(e, plan, cond, limit=1500):
    """cond(e) が真になるまで決定を計画どおりに進める。"""
    for _ in range(limit):
        if cond(e):
            return True
        d = e.advance()
        if d is None:
            return cond(e)
        _answer(e, plan, d)
    return cond(e)


def _cid(e, defn):
    return next(i for i, c in enumerate(e.s.cards) if c.defn == defn)


def _hand_n(e, p=0):
    return len(e.zlist("hand", p))


# ---------- 形 ----------

def test_pilot897_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot897_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot897_form_matches_json_schema():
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


def test_pilot897_bad_continue_rejected():
    bad = copy.deepcopy(FORM_1931)
    bad["abilities"][0]["when"]["event"] = "draw"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1931)
    bad["abilities"][0]["kind"] = "trigger"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    bad = copy.deepcopy(FORM_1931)
    bad["abilities"][0]["continue"] = "yes"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def test_pilot897_enters_as_copies_model_and_fires_enter_trigger(rules):
    """召喚で出場置換を選び T1932 になると、パワー・名前が写り、モデルの
    「出た時」ドローも発火する（「として出る」の公式挙動）。手札は出した1枚
    と引いた1枚で差し引き0。T1930 を手札に残して main を再出現させ、
    ターン終了（コピー切れ）前に観測する。"""
    e = setup(rules, {"hand": ["T1931", "T1930"], "mana": ["T1930"] * 5},
              {"bz": ["T1932", "T1933"]}, seed=897)
    plan = _Plan(repl=["replace"], models=["T1932"])
    _play(e, plan, "play:T1931")
    assert "choose_replacement" in plan.seen
    ch = e.chars_ro(_cid(e, "T1931"))
    assert ch["power"] == 4000
    assert ch["name"] == "試験・モデルD"
    assert _hand_n(e, 0) == 2


def test_pilot897_decline_enters_as_self(rules):
    """出場置換を断れば自分自身のまま出る（ドローなし）。"""
    e = setup(rules, {"hand": ["T1931", "T1930"], "mana": ["T1930"] * 5},
              {"bz": ["T1932"]}, seed=897)
    plan = _Plan(repl=["decline"])
    _play(e, plan, "play:T1931")
    assert "choose_replacement" in plan.seen
    ch = e.chars_ro(_cid(e, "T1931"))
    assert ch["power"] == 2000
    assert ch["name"] == "試験・メモッタ型"
    assert _hand_n(e, 0) == 1


def test_pilot897_no_model_enters_as_self(rules):
    """相手のクリーチャーがいなければ、置換を選んでも become は何もせず
    自分自身のまま出る。"""
    e = setup(rules, {"hand": ["T1931", "T1930"], "mana": ["T1930"] * 5},
              {"bz": []}, seed=897)
    plan = _Plan(repl=["replace"])
    _play(e, plan, "play:T1931")
    ch = e.chars_ro(_cid(e, "T1931"))
    assert ch["power"] == 2000
    assert ch["name"] == "試験・メモッタ型"
    assert _hand_n(e, 0) == 1


def test_pilot897_graveyard_entry_enters_as(rules):
    """墓地からの出場でも出場置換が働く（zone 宣言なしで墓地起点も諮る）。
    モデルの「出た時」ドローも発火する。"""
    e = setup(rules, {"hand": ["T1934", "T1930"], "mana": ["T1930"] * 3,
                      "graveyard": ["T1931"]},
              {"bz": ["T1932"]}, seed=897)
    plan = _Plan(repl=["replace"])
    _play(e, plan, "play:T1934")
    assert "choose_replacement" in plan.seen
    ch = e.chars_ro(_cid(e, "T1931"))
    assert ch["power"] == 4000
    assert ch["name"] == "試験・モデルD"
    assert _hand_n(e, 0) == 2


def test_pilot897_reason_preserved_on_summon(rules):
    """召喚で T1935 になると、理由 summon が保たれ「召喚によって出た時」
    ドローが発火する。"""
    e = setup(rules, {"hand": ["T1931", "T1930"], "mana": ["T1930"] * 5},
              {"bz": ["T1935"]}, seed=897)
    plan = _Plan(repl=["replace"])
    _play(e, plan, "play:T1931")
    ch = e.chars_ro(_cid(e, "T1931"))
    assert ch["power"] == 3000
    assert ch["name"] == "試験・モデルF"
    assert _hand_n(e, 0) == 2


def test_pilot897_reason_preserved_on_effect_entry(rules):
    """墓地からの出場で T1935 になると、理由 put が保たれ「召喚によって
    出た時」ドローは発火しない（instead で move を書き直す近似形では
    こうならない）。"""
    e = setup(rules, {"hand": ["T1934", "T1930"], "mana": ["T1930"] * 3,
                      "graveyard": ["T1931"]},
              {"bz": ["T1935"]}, seed=897)
    plan = _Plan(repl=["replace"])
    _play(e, plan, "play:T1934")
    ch = e.chars_ro(_cid(e, "T1931"))
    assert ch["power"] == 3000
    assert ch["name"] == "試験・モデルF"
    assert _hand_n(e, 0) == 1


def test_pilot897_turn_start_become_and_expiry(rules):
    """置換を断って自分で出た後、次の自分のターンのはじめに may で T1933
    になるとパワー6000になり、ターンが終わると 2000 に戻る。"""
    e = setup(rules, {"hand": ["T1931", "T1930"], "mana": ["T1930"] * 5},
              {"bz": ["T1933"]}, seed=897)
    plan = _Plan(repl=["decline"], mays=[True], models=["T1933"])
    _play(e, plan, "play:T1931")
    assert _until(e, plan, lambda e: e.chars_ro(_cid(e, "T1931"))["power"] == 6000)
    assert "yes_no" in plan.seen
    ch = e.chars_ro(_cid(e, "T1931"))
    assert ch["name"] == "試験・モデルE"
    assert _until(e, plan, lambda e: e.chars_ro(_cid(e, "T1931"))["power"] == 2000)
    assert e.chars_ro(_cid(e, "T1931"))["name"] == "試験・メモッタ型"


def test_pilot897_turn_start_decline(rules):
    """ターンのはじめに may で「いいえ」を選べば自分自身のまま。"""
    e = setup(rules, {"hand": ["T1931", "T1930"], "mana": ["T1930"] * 5},
              {"bz": ["T1933"]}, seed=897)
    plan = _Plan(repl=["decline"], mays=[False])
    _play(e, plan, "play:T1931")
    assert _until(e, plan, lambda e: e.s.turn >= 3)
    assert "yes_no" in plan.seen
    ch = e.chars_ro(_cid(e, "T1931"))
    assert ch["power"] == 2000
    assert ch["name"] == "試験・メモッタ型"
