"""第532弾: saver_race_grant（種族セイバーの付与）。

「自分のスノーフェアリーすべてに『セイバー：スノーフェアリー』を与える」
は、第240弾で確立した static の mod gain（能力の付与）に、第20弾
dm20-038 のセイバー置換形（replace {optional, when: move→graveyard
reason destroy, subject {owner: you, filter, other: true}},
instead: destroy self）を載せれば書けるはず、という設計。
エンジン変更なし。

- T1417 ザノウハウ型（dm24ex4-020）: シンパシー：スノーフェアリー
  ＋マッハファイター＋T・ブレイカー＋CIP 3枚まで引く＋セイバー付与。
- T1418 試験用スノーフェアリー: 守られる側の小型スノーフェアリー。
"""

from tests.conftest import setup
from dmsim.base.workspace import load_rules


def _rules():
    return load_rules()


def _defns(e, zone, p):
    return [e.s.cards[c].defn for c in e.zlist(zone, p)]


def _cid(e, zone, player, defn):
    return next(c for c in e.zlist(zone, player)
                if e.s.cards[c].defn == defn)


# ---------- parse / validation ----------

def test_pilot532_proto_parse():
    t = _rules().cards["T1417"]
    kinds = [ab["kind"] for ab in t.abilities
             if ab["kind"] != "static" or "gain" in (ab.get("mod") or {})
             or ab.get("affects") == "self"]
    statics = [ab for ab in t.abilities if ab["kind"] == "static"]
    sym = [ab for ab in statics
           if ab.get("affects") == "self" and ab.get("zone") == "hand"][0]
    assert sym["zone"] == "hand"
    assert sym["mod"]["cost"]["amount"] == -1
    assert sym["mod"]["cost"]["count"]["filter"] == {
        "races": ["スノーフェアリー"]}
    grant = [ab for ab in statics if "gain" in (ab.get("mod") or {})][0]
    assert grant["affects"]["filter"] == {
        "types": ["creature"], "races": ["スノーフェアリー"]}
    rep = grant["mod"]["gain"][0]
    assert rep["kind"] == "replace" and rep["optional"] is True
    assert rep["when"]["subject"]["other"] is True
    assert rep["when"]["subject"]["filter"] == {
        "races": ["スノーフェアリー"]}
    # gain 内ではマクロ op（destroy）が展開されないため instead は
    # move 形で書く（第240弾 T650 の先例どおり）
    assert rep["instead"] == [{"op": "move",
                                "select": {"ref": "self", "count": 1},
                                "to": "graveyard", "reason": "destroy"}]
    trigs = [ab for ab in t.abilities if ab["kind"] == "trigger"]
    assert len(trigs) == 2
    assert kinds  # 参照のみ


# ---------- シンパシー ----------

def test_t1417_sympathy_counts_snow_fairies():
    e = setup(_rules(), {
        "hand": ["T1417"], "bz": ["T1418", "T1418"],
        "deck": ["T001"] * 10}, {})
    ch = e.chars(_cid(e, "hand", 0, "T1417"))
    assert ch["pay_cost"] == 6        # 8 − スノーフェアリー2体
    e2 = setup(_rules(), {
        "hand": ["T1417"], "deck": ["T001"] * 10}, {})
    ch2 = e2.chars(_cid(e2, "hand", 0, "T1417"))
    assert ch2["pay_cost"] == 8       # 場にいなければ軽減なし


# ---------- セイバー付与の実挙動 ----------

def test_t1417_granted_saver_protects_snow_fairy():
    e = setup(_rules(), {"bz": ["T1417", "T1418"]},
              {"hand": ["T006"], "mana": ["T551"] * 3})
    for _ in range(120):
        if "T1417" in _defns(e, "graveyard", 0):
            break
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and any(
                k.startswith("play:T006") for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if k.startswith("play:T006"))])
        elif d["kind"] == "choose_replacement":
            e.answer([0])             # セイバーで身代わりする
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "T1418" in _defns(e, "bz", 0)          # スノーフェアリーは残る
    assert "T1417" in _defns(e, "graveyard", 0)   # 付与されたセイバーが身代わり


def test_no_saver_without_granter():
    e = setup(_rules(), {"bz": ["T1418"]},
              {"hand": ["T006"], "mana": ["T551"] * 3})
    for _ in range(120):
        if "T1418" in _defns(e, "graveyard", 0):
            break
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and any(
                k.startswith("play:T006") for k in keys):
            e.answer([next(i for i, k in enumerate(keys)
                           if k.startswith("play:T006"))])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "T1418" in _defns(e, "graveyard", 0)   # 付与がなければそのまま破壊


# ---------- CIP: 3枚まで引く ----------

def test_t1417_cip_draws_up_to_three():
    e = setup(_rules(), {
        "hand": ["T1417"],
        "mana": ["T003", "T001"] * 4,
        "deck": ["T001"] * 10}, {})
    for _ in range(300):
        if "T1417" in _defns(e, "bz", 0) and len(e.zlist("hand", 0)) == 3:
            break
        d = e.advance()
        assert d is not None, "game ended"
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main" and "play:T1417" in keys:
            e.answer([keys.index("play:T1417")])
        elif d["kind"] == "pay_mana":
            e.answer(list(range(len(keys))))
        elif d["kind"] == "yes_no" and "yes" in keys:
            e.answer([keys.index("yes")])       # may ドローは毎回引く
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert "T1417" in _defns(e, "bz", 0)
    assert len(e.zlist("hand", 0)) == 3
