# -*- coding: utf-8 -*-
"""第920弾: psychic境界の登録済み表現の検証テスト（proto A/B/C）。

選定（2026-12-19 再開、main 9d8358b 基点）:
- 対象5枚（dmr03-011・dmx22b-043・dmr04-026・dmr05-018・dmr08-011）は
  #885 で登録済みのため、本弾は新規語彙ではなく登録済み表現の検証。
  実施計画は 2026-12-16 の proto 計画（A: 破壊件数分岐、B: reveal_until
  内コスト参照、C: to: hyper 相手所有宛先）。
- 静的確認（main 実ファイル）: (A) destroy の as は BindTask が墓地に
  実在する分だけ束縛する（interpreter.py h_bind）。破壊が置換・防止
  された場合も墓地に居ないため件数0になる。(B) op_reveal_until は
  filter の辞書値を走査前に eval_expr で整数化する（ops.py）。cost_of は
  _chars_val 経由で墓地の新しいオブジェクトのコストを読む。(C) hyper は
  shared: false で、_raw_move は持ち主のリストへ入れる（core.py）。

設計（検証のみ、新規語彙なし）:
- proto T2061（サイキック・バニラ）／T2062（サイキック・破壊されない）／
  T2063（コスト3）／T2064（コスト4）／T2065（コスト5）／T2066（自分の
  クリーチャーのコスト-1常在型）。実カード5枚をそのまま召喚・詠唱して
  実挙動を固定する。
- A: dmr03-011 の cmp count ref 分岐3ケース（破壊成功／対象なし／
  破壊不能→自壊）。exists 分岐との差が出るのは破壊不能ケース。
- B: dmx22b-043 の reveal_until 4ケース（+1で止まる／山札に無い／
  破壊対象なし／コスト修整を受けた破壊対象は印刷コスト+1で探す）。
- C: dmr04-026 の hyper 戻し3ケース＋dmr05-018 の modal 第2モード＋
  dmr08-011 の turn_end may 経路でも相手 hyper に入ること。

結論:
- proto T2061〜T2066。次の番号: パイロット921／プロト T2067。
- 検証結果は各テストの assert のとおり（不合格があれば該当登録の修正を
  数字付きで報告する。独断で登録は消さない）。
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

FORMS = {
    "T2061": {"id": "T2061", "name": "試験・サイキック（バニラ）",
              "types": ["creature", "psychic"], "civs": ["water"], "cost": 4,
              "power": 4000, "races": ["テスト"], "text": ""},
    "T2062": {"id": "T2062", "name": "試験・サイキック（破壊されない）",
              "types": ["creature", "psychic"], "civs": ["water"], "cost": 4,
              "power": 4000, "races": ["テスト"],
              "text": "このクリーチャーは破壊されない。",
              "abilities": [{"kind": "static", "affects": "self",
                             "mod": {"indestructible": True}}]},
    "T2063": {"id": "T2063", "name": "試験・コスト3クリーチャー",
              "types": ["creature"], "civs": ["water"], "cost": 3,
              "power": 3000, "races": ["テスト"], "text": ""},
    "T2064": {"id": "T2064", "name": "試験・コスト4クリーチャー",
              "types": ["creature"], "civs": ["water"], "cost": 4,
              "power": 4000, "races": ["テスト"], "text": ""},
    "T2065": {"id": "T2065", "name": "試験・コスト5クリーチャー",
              "types": ["creature"], "civs": ["water"], "cost": 5,
              "power": 5000, "races": ["テスト"], "text": ""},
    "T2066": {"id": "T2066", "name": "試験・コスト軽減常在型",
              "types": ["creature"], "civs": ["water"], "cost": 2,
              "power": 2000, "races": ["テスト"],
              "text": "自分のクリーチャーのコストを1少なくする。",
              "abilities": [{"kind": "static",
                             "affects": {"zone": "bz", "owner": "you",
                                         "filter": {"types": ["creature"]}},
                             "mod": {"cost": -1}}]},
}


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _cid(e, zone, p, defn):
    for c in e.zlist(zone, p):
        if e.s.cards[c].defn == defn:
            return c
    raise AssertionError(f"{defn} not in {zone} of {p}")


def _opt_defn(o):
    parts = (o.get("key") or "").split(":")
    return parts[1] if len(parts) > 1 else None


def _answer(e, d, st):
    keys = [o["key"] for o in d["options"]]
    k = d["kind"]
    if k == "main":
        played = st.setdefault("played", [])
        if len(played) < st.get("play_times", 1):
            hit = [key for key in st.get("play_keys", []) if key in keys]
            if hit:
                played.append(hit[0])
                e.answer([keys.index(hit[0])])
                return
        e.answer([keys.index("pass")]) if "pass" in keys else e.answer([])
    elif k == "pay_mana":
        e.answer([0])
    elif k == "yes_no":
        wants = st.get("yes_no") or ["yes"]
        i = st.get("yes_no_i", 0)
        st["yes_no_i"] = i + 1
        want = wants[i] if i < len(wants) else "yes"
        e.answer([keys.index(want)])
    elif k == "choose_mode":
        want = f"mode:{st.get('mode', 0)}"
        e.answer([keys.index(want)])
    elif k == "choose_cards":
        want = st.get("choose_want")
        if want is not None:
            idxs = [j for j, o in enumerate(d["options"])
                    if _opt_defn(o) == want][:1]
            e.answer(idxs)
            return
        e.answer(list(range(d.get("min", 1))))
    elif k == "attack":
        e.answer([keys.index("pass")]) if "pass" in keys else e.answer([])
    elif k == "block":
        e.answer([keys.index("no_block")]) if "no_block" in keys else e.answer([0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    elif d.get("min", 0) == 0:
        e.answer([])
    else:
        e.answer(list(range(d["min"])))


def _drive(e, st, stop=None, maxn=1200):
    for _ in range(maxn):
        if e.s.result is not None:
            return "result"
        if stop and stop(e):
            return "stop"
        d = e.advance()
        if d is None:
            return "done"
        _answer(e, d, st)
    raise AssertionError("drive did not settle")


def _set_top(e, p, defns):
    """山札の上から defns の順に並べ替える（残りは元の順のまま後ろへ）。"""
    deck = e.s.zones["deck"][p]
    head = []
    for dn in defns:
        cid = next(c for c in deck if e.s.cards[c].defn == dn and c not in head)
        head.append(cid)
    e.s.zones["deck"][p] = head + [c for c in deck if c not in head]


# ---------- 形 ----------

def test_pilot920_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot920_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot920_form_matches_json_schema():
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


def test_pilot920_bad_forms_rejected():
    bad = copy.deepcopy(FORMS["T2061"])
    bad["types"] = ["bogus"]
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- proto A: dmr03-011 破壊件数分岐 ----------

def _setup_a(rules, bz):
    return setup(rules, {"bz": bz, "hand": ["dmr03-011"], "mana": ["T1662"],
                         "shield": ["T001"]}, {"shield": ["T001"]}, seed=920)


def test_a_destroy_success(rules):
    """自分のサイキックが居る → サイキックが墓地へ行き、自身は残る。"""
    e = _setup_a(rules, ["T2061"])
    st = {"play_keys": ["play:dmr03-011"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2061" in _defns(e_, "graveyard", 0))
    assert "dmr03-011" in _defns(e, "bz", 0)


def test_a_no_psychic_self_destroy(rules):
    """自分のサイキックが居ない → 自身が墓地へ行く。"""
    e = _setup_a(rules, [])
    st = {"play_keys": ["play:dmr03-011"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "dmr03-011" in _defns(e_, "graveyard", 0))
    assert "dmr03-011" not in _defns(e, "bz", 0)


def test_a_indestructible_psychic_self_destroy(rules):
    """サイキックが居るが破壊できない → 件数0で自身が墓地へ行く
    （exists 分岐との差が出るケース）。"""
    e = _setup_a(rules, ["T2062"])
    st = {"play_keys": ["play:dmr03-011"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "dmr03-011" in _defns(e_, "graveyard", 0))
    assert "T2062" in _defns(e, "bz", 0)
    assert "T2062" not in _defns(e, "graveyard", 0)


# ---------- proto B: dmx22b-043 reveal_until 内コスト参照 ----------

def _setup_b(rules, bz, deck_top):
    e = setup(rules, {"bz": bz, "hand": ["dmx22b-043"],
                      "mana": ["T1671", "T1671", "T1671"],
                      "deck": deck_top, "shield": ["T001"]},
              {"shield": ["T001"]}, seed=920)
    _set_top(e, 0, deck_top)
    return e


def test_b_reveal_until_cost_plus_one(rules):
    """コスト3を破壊 → 山札上から コスト5・呪文・コスト4 の順で公開し、
    コスト4で止まって出せる。"""
    e = _setup_b(rules, ["T2063"], ["T2065", "T003", "T2064"])
    st = {"play_keys": ["play:dmx22b-043"], "play_times": 1,
          "choose_want": "T2063"}
    _drive(e, st, stop=lambda e_: "T2064" in _defns(e_, "bz", 0))
    assert "T2063" in _defns(e, "graveyard", 0)
    assert "T2065" in _defns(e, "deck", 0)
    assert "T003" in _defns(e, "deck", 0)


def test_b_reveal_until_no_hit(rules):
    """コスト+1のクリーチャーが山札に無い → 最後まで公開して止まり、
    出せるものは無い（山札切れ敗北にはならない）。"""
    e = _setup_b(rules, ["T2063"], ["T2065", "T003"])
    st = {"play_keys": ["play:dmx22b-043"], "play_times": 1,
          "choose_want": "T2063"}
    _drive(e, st, stop=lambda e_: "dmx22b-043" in _defns(e_, "graveyard", 0))
    assert e.s.result is None
    assert "T2063" in _defns(e, "graveyard", 0)
    assert _defns(e, "bz", 0) == []


def test_b_no_destroy_target(rules):
    """自分のクリーチャーが居ない → 破壊対象が無く、後続の公開は
    起きない（if cmp count>=1 で守られている）。"""
    e = _setup_b(rules, [], ["T2064"])
    deck_before = _defns(e, "deck", 0)
    st = {"play_keys": ["play:dmx22b-043"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "dmx22b-043" in _defns(e_, "graveyard", 0))
    assert "T2064" in _defns(e, "deck", 0)
    assert _defns(e, "bz", 0) == []
    assert len(_defns(e, "deck", 0)) == len(deck_before)


def test_b_cost_modified_target_uses_printed_cost(rules):
    """コスト修整（-1）を受けたコスト3クリーチャーを破壊した場合も、
    探すコストは印刷コスト3+1=4。エンジンの cost（参照用）は修整で
    変わらず、変わるのは pay_cost だけ（core.py のコスト計算）。"""
    e = _setup_b(rules, ["T2063", "T2066"], ["T2063", "T2064"])
    ch = e.chars(_cid(e, "bz", 0, "T2063"))
    assert ch["pay_cost"] == 2   # 修整は効いている
    assert ch["cost"] == 3       # 参照用コストは印刷値のまま
    st = {"play_keys": ["play:dmx22b-043"], "play_times": 1,
          "choose_want": "T2063"}
    # 印刷コスト読みなら cost4 の T2064 が出る。修整後読み（2+1=3）なら
    # 山札上の T2063（コスト3）で止まってしまう。
    _drive(e, st, stop=lambda e_: "T2064" in _defns(e_, "bz", 0))
    assert "T2064" in _defns(e, "bz", 0)


# ---------- proto C: to: hyper 相手所有宛先 ----------

def test_c_return_to_opp_hyper(rules):
    """相手のサイキックが相手の hyper に入り、自分の hyper には入らない。
    移動後はバトルゾーンのサイキック存在条件が偽になる。"""
    e = setup(rules, {"hand": ["dmr04-026"],
                      "mana": ["T1670", "T1670", "T1670",
                               "T1671", "T1671", "T1671"],
                      "shield": ["T001"]},
              {"bz": ["T2061"], "shield": ["T001"]}, seed=920)
    st = {"play_keys": ["play:dmr04-026"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2061" in _defns(e_, "hyper", 1))
    cid = _cid(e, "hyper", 1, "T2061")
    assert e.s.cards[cid].controller == 1
    assert "T2061" not in _defns(e, "hyper", 0)
    assert "T2061" not in _defns(e, "bz", 1)


def test_c_no_psychic_noop(rules):
    """相手のサイキックが居ない → 何も起きずエラーにもならない。"""
    e = setup(rules, {"hand": ["dmr04-026"],
                      "mana": ["T1670", "T1670", "T1670",
                               "T1671", "T1671", "T1671"],
                      "shield": ["T001"]},
              {"shield": ["T001"]}, seed=920)
    st = {"play_keys": ["play:dmr04-026"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "dmr04-026" in _defns(e_, "bz", 0))
    assert _defns(e, "hyper", 1) == []


def test_c_modal_second_mode(rules):
    """dmr05-018 の modal 第2モードでも相手 hyper に入る。"""
    e = setup(rules, {"hand": ["dmr05-018"], "mana": ["T1671"] * 6,
                      "shield": ["T001"]},
              {"bz": ["T2061"], "shield": ["T001"]}, seed=920)
    st = {"play_keys": ["play:dmr05-018"], "play_times": 1, "mode": 1}
    _drive(e, st, stop=lambda e_: "T2061" in _defns(e_, "hyper", 1))
    assert "T2061" not in _defns(e, "bz", 1)


def test_c_turn_end_may(rules):
    """dmr08-011 の turn_end may（2つ目）でも相手 hyper に入る。
    1つ目のバウンス may は断る。"""
    e = setup(rules, {"hand": ["dmr08-011"], "mana": ["T1671"] * 7,
                      "shield": ["T001"]},
              {"bz": ["T2061"], "shield": ["T001"]}, seed=920)
    st = {"play_keys": ["play:dmr08-011"], "play_times": 1,
          "yes_no": ["no", "yes"]}
    _drive(e, st, stop=lambda e_: "T2061" in _defns(e_, "hyper", 1))
    assert "T2061" not in _defns(e, "hand", 1)
