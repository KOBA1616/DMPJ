# -*- coding: utf-8 -*-
"""第919弾: GR定型の意味検証＋GRクリーチャー戻しSBA（エンジンパイロット）。

選定（2026-12-19 再開、main 9d8358b 基点）:
- rejects 201件の再センサスで、gr_summon 6件中5件（dm23rp4x-tr06・
  dmex19-057・dmex05-021・dmrp12-s06・dmrp20-a12）は dm26ex4-cho016/048/
  029/009/017 の aliases として登録済みで stale 掃除済み。残るGR対象は
  dmex19-ms09（gr_summon）と dmex19-ms10（master_gods、GR3回含む）。
- GR定型（op: move、select {zone: gr, owner: you, from_top: 1}、to: bz、
  reason: summon）は移植済みカード146件で使用中。表現側の検証6点
  （zones.yaml の gr ordered・from_top selector・reason: summon の summon
  イベント＋召喚酔い・enter_bz deny・複数回の処理順）は main 静的確認で
  成立。複数回GR召喚は一連の効果で、CIPは効果完了後に解決する
  （公式Q&A 46625。夕方文書の「CIPが2回目の前に解決する」は誤りで、
  本弾の実測で訂正）。残り1点はエンジン側の不足: GRクリーチャーが離脱時に「墓地→
  超GRの一番下」へ戻る状況起因処理が _sba_tasks に無かった。

設計:
- 表現（新規語彙なし）: GR定型そのまま。proto T2050（GR召喚1回呪文）／
  T2053（2回）で定型本体を、T2051（GR・CIP1ドロー）／T2054（GR・CIP任意
  1ドロー）／T2052（GRバニラ）で召喚の意味と複数回の処理順を固定する。
- エンジン（SBA追加）: _sba_tasks に「GR型カードが bz/gr/abyss 以外の
  ゾーンにあれば持ち主の超GRの一番下へ置く」を追加（ordered ゾーンへの
  追加は末尾＝一番下）。破壊時は墓地イベントを先に通す2段で、「墓地に
  置かれた時」誘発は発火するが解決前に墓地を離れる（公式Q&A 41753）。
  深淵（abyss）送りは例外で戻らない。変身コピーはカード自体がGR型で
  ないため対象外（fdef の types で判定）。
- 検証: T2055（墓地見張り: event.subject がまだ生きていれば2ドロー、
  なければ1ドロー）で「誘発は発火し、解決時にはGRが墓地に居ない」ことを
  固定する。T2056（自軍破壊）／T2057（手札戻し）／T2058（マナ置き）／
  T2059（深淵送り）で離脱先を固定する。

結論:
- proto T2050〜T2060。次の番号: パイロット920／プロト T2061。
- GR定型は合格（表現の正しさ）。GR戻しSBAは本弾で実装し、GR7件の登録
  可否とは分離して判定する前提が解消した。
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

_GR_MOVE = {"op": "move",
            "select": {"zone": "gr", "owner": "you", "from_top": 1, "count": 1},
            "to": "bz", "reason": "summon"}

FORMS = {
    "T2050": {"id": "T2050", "name": "試験・GR召喚呪文",
              "types": ["spell"], "civs": ["fire"], "cost": 1, "mana": 1,
              "text": "GR召喚する。", "spell": [copy.deepcopy(_GR_MOVE)]},
    "T2051": {"id": "T2051", "name": "試験・GRクリーチャー（出た時1ドロー）",
              "types": ["creature", "gr"], "civs": ["fire"], "cost": 3,
              "power": 3000, "races": ["テスト"],
              "text": "このクリーチャーが出た時、カードを1枚引く。",
              "abilities": [{"kind": "trigger",
                             "when": {"event": "move", "to": "bz", "subject": "self"},
                             "effect": [{"op": "draw", "count": 1}]}]},
    "T2052": {"id": "T2052", "name": "試験・GRクリーチャー（バニラ）",
              "types": ["creature", "gr"], "civs": ["fire"], "cost": 2,
              "power": 2000, "races": ["テスト"], "text": ""},
    "T2053": {"id": "T2053", "name": "試験・GR召喚2回呪文",
              "types": ["spell"], "civs": ["fire"], "cost": 1, "mana": 1,
              "text": "GR召喚を2回する。",
              "spell": [copy.deepcopy(_GR_MOVE), copy.deepcopy(_GR_MOVE)]},
    "T2054": {"id": "T2054", "name": "試験・GRクリーチャー（出た時任意1ドロー）",
              "types": ["creature", "gr"], "civs": ["fire"], "cost": 3,
              "power": 3000, "races": ["テスト"],
              "text": "このクリーチャーが出た時、カードを1枚引いてもよい。",
              "abilities": [{"kind": "trigger",
                             "when": {"event": "move", "to": "bz", "subject": "self"},
                             "effect": [{"op": "may",
                                         "body": [{"op": "draw", "count": 1}]}]}]},
    "T2055": {"id": "T2055", "name": "試験・墓地見張り",
              "types": ["creature"], "civs": ["fire"], "cost": 2,
              "power": 2000, "races": ["テスト"],
              "text": "自分のGRクリーチャーが墓地に置かれた時、そのGRクリーチャーがまだ墓地にあればカードを2枚引き、なければ1枚引く。",
              "abilities": [{"kind": "trigger",
                             "when": {"event": "move", "to": "graveyard",
                                      "subject": {"owner": "you", "other": True,
                                                  "filter": {"types": ["gr"]}}},
                             "effect": [{"op": "if",
                                         "cond": {"exists": {"ref": "event.subject"}},
                                         "then": [{"op": "draw", "count": 2}],
                                         "else": [{"op": "draw", "count": 1}]}]}]},
    "T2056": {"id": "T2056", "name": "試験・自軍破壊呪文",
              "types": ["spell"], "civs": ["fire"], "cost": 1, "mana": 1,
              "text": "自分のクリーチャーを1体破壊する。",
              "spell": [{"op": "destroy",
                         "select": {"zone": "bz", "owner": "you",
                                    "filter": {"types": ["creature"]}, "count": 1}}]},
    "T2057": {"id": "T2057", "name": "試験・自軍手札戻し呪文",
              "types": ["spell"], "civs": ["fire"], "cost": 1, "mana": 1,
              "text": "自分のクリーチャーを1体、持ち主の手札に戻す。",
              "spell": [{"op": "move",
                         "select": {"zone": "bz", "owner": "you",
                                    "filter": {"types": ["creature"]}, "count": 1},
                         "to": "hand", "reason": "return"}]},
    "T2058": {"id": "T2058", "name": "試験・自軍マナ置き呪文",
              "types": ["spell"], "civs": ["fire"], "cost": 1, "mana": 1,
              "text": "自分のクリーチャーを1体、持ち主のマナゾーンに置く。",
              "spell": [{"op": "move",
                         "select": {"zone": "bz", "owner": "you",
                                    "filter": {"types": ["creature"]}, "count": 1},
                         "to": "mana", "reason": "put"}]},
    "T2059": {"id": "T2059", "name": "試験・自軍深淵送り呪文",
              "types": ["spell"], "civs": ["fire"], "cost": 1, "mana": 1,
              "text": "自分のクリーチャーを1体、深淵に置く。",
              "spell": [{"op": "move",
                         "select": {"zone": "bz", "owner": "you",
                                    "filter": {"types": ["creature"]}, "count": 1},
                         "to": "abyss", "reason": "put"}]},
    "T2060": {"id": "T2060", "name": "試験・召喚見張り",
              "types": ["creature"], "civs": ["fire"], "cost": 2,
              "power": 2000, "races": ["テスト"],
              "text": "自分のクリーチャーが召喚された時、カードを1枚引く。",
              "abilities": [{"kind": "trigger",
                             "when": {"event": "summon",
                                      "subject": {"owner": "you", "other": True}},
                             "effect": [{"op": "draw", "count": 1}]}]},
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
        e.answer([keys.index("yes")])
    elif k == "choose_cards":
        want = st.get("choose_want")
        if want is not None:
            idxs = [j for j, o in enumerate(d["options"])
                    if _opt_defn(o) == want][:1]
            e.answer(idxs)
            return
        e.answer(list(range(d.get("min", 1))))
    elif k == "attack":
        if "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer([])
    elif k == "block":
        e.answer([keys.index("no_block")]) if "no_block" in keys else e.answer([0])
    elif "pass" in keys:
        e.answer([keys.index("pass")])
    elif d.get("min", 0) == 0:
        e.answer([])
    else:
        e.answer(list(range(d["min"])))


def _drive(e, st, stop=None, record=None, maxn=800):
    for _ in range(maxn):
        if e.s.result is not None:
            return "result"
        if stop and stop(e):
            return "stop"
        d = e.advance()
        if d is None:
            return "done"
        if record is not None:
            record.append(d)
        _answer(e, d, st)
    raise AssertionError("drive did not settle")


# ---------- 形 ----------

def test_pilot919_proto_form():
    for did, form in FORMS.items():
        assert {k: v for k, v in find(PROTO, did).items()
                if k != "source"} == form


def test_pilot919_parse():
    for form in FORMS.values():
        assert parse_card(copy.deepcopy(form), TABLES) is not None


def test_pilot919_form_matches_json_schema():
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


def test_pilot919_bad_forms_rejected():
    bad = copy.deepcopy(FORMS["T2050"])
    bad["spell"][0]["select"]["zone"] = "bogus"
    with pytest.raises(DefError):
        parse_card(bad, TABLES)


# ---------- 実挙動: GR定型本体（GR-P1） ----------

def _setup919(rules, p0, seed=919):
    return setup(rules, p0, {"shield": ["T001"]}, seed=seed)


def test_gr_summon_basic(rules):
    """GR召喚1回: 超GRの一番上が出て CIP と「召喚された時」誘発が発火し、
    召喚酔いがある。2枚目は超GRに残る。
    注: scenario の gr 指定は _raw_move の top 挿入で逆順になるため、
    一番上にしたいカードを最後に書く。"""
    e = _setup919(rules, {"bz": ["T2060"], "hand": ["T2050"], "mana": ["T1659"],
                          "gr": ["T2052", "T2051"], "shield": ["T001"]})
    deck_before = len(_defns(e, "deck", 0))
    st = {"play_keys": ["play:T2050"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2051" in _defns(e_, "bz", 0)
           and len(_defns(e_, "deck", 0)) == deck_before - 2)
    cid = _cid(e, "bz", 0, "T2051")
    assert e.s.cards[cid].entered_turn == e.s.turn  # 召喚酔い
    assert _defns(e, "gr", 0) == ["T2052"]
    # CIP 1ドロー＋召喚見張り1ドローで山札が2枚減る
    assert len(_defns(e, "deck", 0)) == deck_before - 2


def test_gr_summon_no_attack_same_turn(rules):
    """GR召喚したクリーチャーはそのターン攻撃できない（召喚酔い）。
    ターン3に召喚し、同ターンの攻撃可否の述語で固定する。"""
    e = _setup919(rules, {"hand": ["T2050"], "mana": ["T1659"],
                          "gr": ["T2052"], "shield": ["T001"]})
    st = {"play_keys": ["play:T2050"], "play_times": 1}
    atk = None
    for _ in range(200):
        d = e.advance()
        assert d is not None
        if d["kind"] == "attack":
            atk = d
            break
        if d["kind"] == "main" and e.s.turn < 3:
            keys = [o["key"] for o in d["options"]]
            e.answer([keys.index("pass")])
        else:
            _answer(e, d, st)
    # ターン3にGR召喚し、ターン3の攻撃ステップでは選択肢が出ず（決定自体が
    # 現れない）、次の自分のターン（ターン5）の攻撃決定で初めて現れる。
    cid = _cid(e, "bz", 0, "T2052")
    assert e.s.cards[cid].entered_turn == 3
    assert atk is not None and e.s.turn == 5
    assert any(o["key"].startswith("attack:T2052") for o in atk["options"])
    assert e._can_attack(cid)


def test_gr_summon_empty_is_noop(rules):
    """超GRが空の GR召喚は何も起こさず、エラーにもならない。"""
    e = _setup919(rules, {"hand": ["T2050"], "mana": ["T1659"],
                          "gr": [], "shield": ["T001"]})
    st = {"play_keys": ["play:T2050"], "play_times": 1}
    _drive(e, st, stop=lambda e_: "T2050" in _defns(e_, "graveyard", 0))
    assert _defns(e, "bz", 0) == []
    assert _defns(e, "gr", 0) == []


def test_gr_summon_twice_sequential(rules):
    """GR召喚2回は一連の効果として処理され、1回目で出たGRクリーチャーの
    CIP は2回目のGR召喚の後（効果完了後）に解決する（公式Q&A 46625:
    「先に2回目のGR召喚をする必要がある。効果処理中に他の能力を割り込
    ませることはできない」）。"""
    e = _setup919(rules, {"hand": ["T2053"], "mana": ["T1659"],
                          "gr": ["T2052", "T2054"], "shield": ["T001"]})
    deck_before = len(_defns(e, "deck", 0))
    st = {"play_keys": ["play:T2053"], "play_times": 1}
    seen_yes_no = False
    for _ in range(200):
        d = e.advance()
        assert d is not None
        if d["kind"] == "yes_no":
            # CIP の諮問時点では2回目のGR召喚も完了している
            assert "T2054" in _defns(e, "bz", 0)
            assert "T2052" in _defns(e, "bz", 0)
            assert _defns(e, "gr", 0) == []
            seen_yes_no = True
            _answer(e, d, st)
            break
        _answer(e, d, st)
    assert seen_yes_no
    _drive(e, st, stop=lambda e_: len(_defns(e_, "deck", 0)) == deck_before - 1)
    assert len(_defns(e, "deck", 0)) == deck_before - 1  # CIP の1ドロー


# ---------- 実挙動: GR戻しSBA（GR-P2） ----------

def test_gr_return_on_destroy(rules):
    """GRクリーチャーを破壊すると墓地イベントの後に超GRの一番下へ戻る。
    「墓地に置かれた時」誘発は発火するが、解決時にはGRは墓地に居ない
    （公式Q&A 41753）ため、見張りは1ドロー側になる。"""
    e = _setup919(rules, {"bz": ["T2055", "T2052"], "hand": ["T2056"],
                          "mana": ["T1659"], "gr": ["T2051"],
                          "shield": ["T001"]})
    deck_before = len(_defns(e, "deck", 0))
    st = {"play_keys": ["play:T2056"], "play_times": 1, "choose_want": "T2052"}
    _drive(e, st, stop=lambda e_: _defns(e_, "gr", 0) == ["T2051", "T2052"]
           and "T2056" in _defns(e_, "graveyard", 0))
    assert "T2052" not in _defns(e, "graveyard", 0)
    assert _defns(e, "gr", 0) == ["T2051", "T2052"]  # 一番下
    # 見張りの誘発は発火し（1ドロー）、2ドロー側にはならない
    assert len(_defns(e, "deck", 0)) == deck_before - 1


def test_gr_return_on_bounce(rules):
    """GRクリーチャーを手札に戻そうとしても、手札には入らず超GRの一番下へ。"""
    e = _setup919(rules, {"bz": ["T2052"], "hand": ["T2057"],
                          "mana": ["T1659"], "gr": ["T2051"],
                          "shield": ["T001"]})
    st = {"play_keys": ["play:T2057"], "play_times": 1, "choose_want": "T2052"}
    _drive(e, st, stop=lambda e_: _defns(e_, "gr", 0) == ["T2051", "T2052"])
    assert "T2052" not in _defns(e, "hand", 0)


def test_gr_return_on_mana_put(rules):
    """GRクリーチャーをマナに置いても超GRの一番下へ戻る。"""
    e = _setup919(rules, {"bz": ["T2052"], "hand": ["T2058"],
                          "mana": ["T1659"], "gr": ["T2051"],
                          "shield": ["T001"]})
    st = {"play_keys": ["play:T2058"], "play_times": 1, "choose_want": "T2052"}
    _drive(e, st, stop=lambda e_: _defns(e_, "gr", 0) == ["T2051", "T2052"])
    assert "T2052" not in _defns(e, "mana", 0)


def test_gr_abyss_exception(rules):
    """深淵送りされたGRクリーチャーは超GRに戻らない。"""
    e = _setup919(rules, {"bz": ["T2052"], "hand": ["T2059"],
                          "mana": ["T1659"], "gr": ["T2051"],
                          "shield": ["T001"]})
    st = {"play_keys": ["play:T2059"], "play_times": 1, "choose_want": "T2052"}
    _drive(e, st, stop=lambda e_: "T2052" in _defns(e_, "abyss", 0)
           and "T2059" in _defns(e_, "graveyard", 0))
    assert _defns(e, "gr", 0) == ["T2051"]
