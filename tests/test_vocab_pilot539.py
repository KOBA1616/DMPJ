"""語彙パイロット第539弾: no_untap_next_without_tap
（タップを伴わない「次の相手のターンのはじめにアンタップしない」、pure 2件）。

不足は「タップさせずに凍結の印だけを付ける」形が無かったこと。
既存の凍結は tap の no_untap_next（第1弾・第10弾の型）で、
タップと一体だった。本弾で op freeze を新設する:

- op freeze {select}: 選んだカードに Card.no_untap_next の
  印を付けるだけの旗立て型 op（hyper_release／flip_down と
  同じ直操作で、イベントは作らない）。印は持ち主のターン
  開始のアンタップステップで消費される（turn.py）。
  対象がタップしているかどうかは問わない。
- opvocab.py の OP_ARGS に 'freeze': {'select': 'selector'}
  を追加し、card.schema.json を再生成（差分は freeze のみ）。

対象の2型:
- dm23bd5-013 初不型: 出た時／自分が名前に《スパーク》と
  ある呪文を唱えた時、相手のクリーチャーすべてに印を付ける
  （タップはしない）。呪文面は S・トリガー＋全体タップの既存形。
- dm23rp4x-040 ルベル型: 革命チェンジ（declare＋swap の
  確立形）＋出た時、相手のエレメント1つと相手のマナゾーンの
  カード1枚に印を付ける。

proto:
- T1432（初不型、dm23bd5-013 のツインパクト写し）
- T1433（ルベル型、dm23rp4x-040）
"""
import copy
import json
from pathlib import Path

import pytest

from dmsim.cards.defs import DefError, load_tables, parse_card  # noqa: E402
from tests._conv_cache import PROTO, find  # noqa: E402
from tests.conftest import setup  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TABLES = load_tables()

_FREEZE_ALL_OPP_CREATURES = {
    "op": "freeze",
    "select": {"zone": "bz", "owner": "opp",
               "filter": {"types": ["creature"]}, "count": "all"}}

FORM_1432 = {
    "id": "T1432", "name": "龍装の調べ 初不 / ホーリー・スパーク",
    "mana": 1,
    "text": ("ブロッカー\nW・ブレイカー\n"
             "このクリーチャーが出た時または自分が名前に"
             "《スパーク》とある呪文を唱えた時、相手の"
             "クリーチャーは次の相手のターンのはじめに"
             "アンタップしない。\n／ S・トリガー\n"
             "相手のクリーチャーをすべてタップする。"),
    "faces": [
        {"name": "龍装の調べ 初不",
         "types": ["creature"], "civs": ["light"],
         "cost": 6, "power": 7500,
         "races": ["ドラゴンギルド", "メタリカ"],
         "keywords": ["blocker", "double_breaker"],
         "abilities": [
             {"kind": "trigger",
              "when": {"event": "move", "to": "bz", "subject": "self"},
              "effect": [copy.deepcopy(_FREEZE_ALL_OPP_CREATURES)]},
             {"kind": "trigger",
              "when": {"event": "cast",
                       "subject": {"owner": "you",
                                   "filter": {"types": ["spell"],
                                              "name_has": "スパーク"}}},
              "effect": [copy.deepcopy(_FREEZE_ALL_OPP_CREATURES)]},
         ]},
        {"name": "ホーリー・スパーク",
         "types": ["spell"], "civs": ["light"], "cost": 6,
         "keywords": ["s_trigger"],
         "spell": [
             {"op": "tap",
              "select": {"zone": "bz", "owner": "opp",
                         "filter": {"types": ["creature"]},
                         "count": "all"}}]},
    ],
}

FORM_1433 = {
    "id": "T1433", "name": "ルベル・ゴル・ゲルス型",
    "types": ["creature"], "civs": ["light", "darkness"],
    "cost": 7, "power": 9500,
    "races": ["メカ・エンジェル・コマンド"],
    "mana": 1,
    "keywords": ["double_breaker"],
    "abilities": [
        {"kind": "declare", "zone": "hand",
         "when": {"event": "attack",
                  "subject": {"owner": "you",
                              "filter": {"cost_ge": 5,
                                         "race_has": "メカ"}}},
         "effect": [
             {"op": "swap",
              "out": {"ref": "event.subject"},
              "in": {"ref": "self"}}]},
        {"kind": "trigger",
         "when": {"event": "move", "to": "bz", "subject": "self"},
         "effect": [
             {"op": "freeze",
              "select": {"zone": "bz", "owner": "opp", "count": 1}},
             {"op": "freeze",
              "select": {"zone": "mana", "owner": "opp", "count": 1}},
         ]},
    ],
    "text": ("革命チェンジ：コスト５以上のメカ（自分のコスト５以上の"
             "メカが攻撃する時、そのクリーチャーと手札にあるこの"
             "クリーチャーを入れ替えてもよい）\n"
             "W・ブレイカー（このクリーチャーはシールドを２つブレイクする）\n"
             "このクリーチャーが出た時、相手のエレメント１つと、相手の"
             "マナゾーンにあるカードを１枚選ぶ。次の相手のターンのはじめに、"
             "それらのカードはアンタップしない。"),
}


def test_parse_and_skeleton_1432():
    d = find(PROTO, "T1432")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1432


def test_parse_and_skeleton_1433():
    d = find(PROTO, "T1433")
    assert d is not None
    assert {k: v for k, v in d.items() if k != "source"} == FORM_1433


def test_pilot539_form_matches_json_schema():
    try:
        import jsonschema
    except ImportError:
        pytest.skip("jsonschema が無いため省略")
    schema = json.loads(
        (ROOT / "data/schema/card.schema.json")
        .read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    for form in (FORM_1432, FORM_1433):
        errs = list(v.iter_errors(copy.deepcopy(form)))
        assert not errs, [str(e)[:200] for e in errs]


def test_pilot539_invalid_forms():
    # freeze に未知の引数
    bad = copy.deepcopy(FORM_1433)
    bad["abilities"][1]["effect"][0]["bogus"] = 1
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    # freeze に select が無い
    bad = copy.deepcopy(FORM_1433)
    del bad["abilities"][1]["effect"][0]["select"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)
    # freeze の select に未知ゾーン
    bad = copy.deepcopy(FORM_1433)
    bad["abilities"][1]["effect"][0]["select"]["zone"] = "moon"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動 ----------

def _drive(e, hook, limit=900):
    """hook(e, d, keys) は答えのリスト / None（既定） / "stop" を返す。"""
    for _ in range(limit):
        d = e.advance()
        if d is None:
            return
        keys = [o["key"] for o in d["options"]]
        ans = hook(e, d, keys)
        if ans == "stop":
            return
        if ans is not None:
            e.answer(ans)
            continue
        kind = d["kind"]
        if kind == "pay_mana":
            e.answer([0])
        elif kind == "block":
            e.answer([keys.index("no_block")])
        elif kind == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    raise AssertionError("drive did not finish")


def _play_hook(tid, st):
    """ツインパクトは play:<id>:<面番号> になるため接頭辞で照合する。"""
    def hook(e, d, keys):
        if d["kind"] == "main" and not st.get("played"):
            for i, k in enumerate(keys):
                if k == f"play:{tid}" or k.startswith(f"play:{tid}:"):
                    st["played"] = True
                    return [i]
        return None
    return hook


def _chain(*hooks):
    def hook(e, d, keys):
        for h in hooks:
            ans = h(e, d, keys)
            if ans is not None:
                return ans
        return None
    return hook


def _states(e, zone, player):
    """(defn, tapped, no_untap_next) の一覧。bz は共有ゾーン
    なので controller で絞る。"""
    return [(e.s.cards[c].defn, e.s.cards[c].tapped,
             e.s.cards[c].no_untap_next)
            for c in e.zlist(zone, player)
            if zone != "bz" or e.s.cards[c].controller == player]


def test_shohatsu_cip_freezes_all_opponent_creatures(rules):
    """初不型の出た時: 相手のクリーチャーすべてに印が付く。
    タップはしない（タップ状態は変わらない）。自軍には付かない。
    印は自分の攻撃フェイズの決定時点で観測する
    （相手ターン開始で消費されるため）。"""
    e = setup(rules,
              {"hand": ["T1432"], "mana": ["T004"] * 6, "bz": ["T005"]},
              {"bz": ["T001", "T005"]})
    tapped_cid = next(c for c in e.zlist("bz", 1)
                      if e.s.cards[c].defn == "T001"
                      and e.s.cards[c].controller == 1)
    e.s.cards[tapped_cid].tapped = True
    st = {}
    snap = {}

    def stop(e, d, keys):
        if st.get("played") and d["kind"] == "attack" and d["player"] == 0:
            snap["bz1"] = _states(e, "bz", 1)
            snap["bz0"] = _states(e, "bz", 0)
            return "stop"
        return None

    _drive(e, _chain(_play_hook("T1432", st), stop))
    assert st.get("played") and snap
    assert sorted(snap["bz1"]) == [("T001", True, True),
                                   ("T005", False, True)]
    assert all(not f for _, _, f in snap["bz0"])


def test_shohatsu_freeze_blocks_next_opponent_untap(rules):
    """印の消費: 次の相手のターンのはじめ、タップした凍結
    クリーチャーはアンタップせず印は消える。凍結されていない
    相手のマナは通常通りアンタップする。"""
    e = setup(rules,
              {"hand": ["T1432"], "mana": ["T004"] * 6},
              {"bz": ["T001", "T005"], "mana": ["T008"]})
    tapped_cid = next(c for c in e.zlist("bz", 1)
                      if e.s.cards[c].defn == "T001"
                      and e.s.cards[c].controller == 1)
    e.s.cards[tapped_cid].tapped = True
    for c in e.zlist("mana", 1):
        e.s.cards[c].tapped = True
    st = {}
    snap = {}

    def stop(e, d, keys):
        if st.get("played") and d["kind"] == "charge" and d["player"] == 1:
            snap["bz"] = _states(e, "bz", 1)
            snap["mana"] = _states(e, "mana", 1)
            return "stop"
        return None

    _drive(e, _chain(_play_hook("T1432", st), stop))
    assert st.get("played") and snap
    # T001: タップのまま＋印は消費済み。T005: 印だけ消費（元々アンタップ）
    assert sorted(snap["bz"]) == [("T001", True, False),
                                  ("T005", False, False)]
    # 対照: 凍結されていないマナはアンタップしている
    assert snap["mana"] == [("T008", False, False)]


def test_rubel_cip_freezes_chosen_element_and_mana(rules):
    """ルベル型の出た時: 相手のエレメント1つとマナ1枚だけに
    印が付く。タップはしない。
    エレメント側の印は2番目の選択（マナ）の決定時点で観測し、
    マナ側は次の相手ターン開始での消費効果で観測する
    （選んだタップ済みマナだけが起きない）。"""
    e = setup(rules,
              {"hand": ["T1433"],
               "mana": ["T004", "T008"] + ["T001"] * 5},
              {"bz": ["T001"], "mana": ["T008", "T009"]})
    for c in e.zlist("mana", 1):
        e.s.cards[c].tapped = True
    st = {}
    snap = {}

    def hook(e, d, keys):
        if st.get("played") and d["kind"] == "choose_cards" \
                and "bz1_at_choice" not in snap:
            snap["bz1_at_choice"] = _states(e, "bz", 1)
        if st.get("played") and d["kind"] == "charge" and d["player"] == 1:
            snap["mana1"] = _states(e, "mana", 1)
            snap["bz1"] = _states(e, "bz", 1)
            return "stop"
        return None

    _drive(e, _chain(_play_hook("T1433", st), hook))
    assert st.get("played") and "bz1_at_choice" in snap and "mana1" in snap
    # 選択時点: エレメントはタップせず印だけ付いている
    assert snap["bz1_at_choice"] == [("T001", False, True)]
    # 相手ターン開始: 選んだマナ（先頭の T008）だけ起きず、印は消費。
    # 選ばなかった T009 は通常通りアンタップする
    assert snap["mana1"] == [("T008", True, False), ("T009", False, False)]
    # エレメントの印も消費済み（元々アンタップなので見た目は不変）
    assert snap["bz1"] == [("T001", False, False)]
    assert all(not f for _, _, f in _states(e, "bz", 0))
    assert all(not f for _, _, f in _states(e, "mana", 0))
