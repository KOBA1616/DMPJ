"""統合移植（2026-12-12）: dokindam_gacha（ドキンダム・ガチャ）。
resync 側の第765弾を main cc7917d4 へ移植したもの。main には同番号の
第765弾テストが別内容で存在するため、ファイル名・プロト番号を付け替えた
（T1755→T1892、T1756→T1893、T1757→T1894）。
元の語彙パイロット第765弾: dokindam_gacha（ドキンダム・ガチャ）。

「ドキンダム・ガチャをN度回す。回すたびに、その能力を使う。」
ガチャは DMD-35 のガチャフィギュアの出目で決まる公開のランダム効果で、
出目と能力の対応表は公式に定まっている（Duel Masters Wiki「Gacha Figure」）:

- 1 グレイブ: 自分の山札の上から3枚を墓地に置く
- 2 リプレニッシュ: カードを1枚引く
- 3 リサイクル: 自分の墓地からカードを1枚選び、手札に戻す
- 4 フォーゲット: 相手は手札を1枚捨てる（相手が選ぶ）
- 5 ウィークン: 相手のクリーチャー1体を選び、このターンの終わりまでパワーを -9000 する
- 6 リバイブ: 自分の墓地から進化ではないクリーチャー1体をバトルゾーンに出す

新語彙は op **gacha** の kind 追加（`{op: gacha, kind: dokindam, times: N}`）。
第268弾（ドギラゴン・ガチャ）のタスク・公開記録・逐次解決の枠組みをそのまま使い、
出目表だけを kind 別にする（defs の kind 検証＋ops.py の _GACHA_NAMES /
_gacha_spin_ops を kind 別に一般化）。6つの効果はすべて既存語彙の組み合わせ
（move / draw / modify power）で、新しい効果語彙は要らない。

注意（第765弾の調査で確認）: op: mill / op: discard は converted.yaml には
使われているが OPS に登録が無く、実行時に KeyError になる潜伏債務。ここでは
使わず、グレイブは move {from_top: 3} → graveyard、フォーゲットは move
{chooser: opponent} → graveyard（reason: discard）で書く。フォーゲットの
chooser: opponent は「相手が選んで捨てる」（第185弾の chooser 意味論）。
ウィークンの modify {power: -9000, duration: end_of_turn} は dmd10-001 の
-6000 形と同じ。
"""
import pytest
from tests.conftest import setup

from dmsim.cards.defs import DefError, load_tables, parse_card
from dmsim.base.workspace import load_rules

TABLES = load_tables()

_NAMES = {1: "grave", 2: "replenish", 3: "recycle", 4: "forget", 5: "weaken", 6: "revive"}


def _defns(e, zone, p):
    # zlist("bz", p) は共有ゾーンで両軍分を含むため、バトルゾーンは bz_tops で絞る
    if zone == "bz":
        return sorted(e.cdef(c).id for c in e.bz_tops(p))
    return sorted(e.cdef(c).id for c in e.zlist(zone, p))


def _by_defn(e, zone, p):
    if zone == "bz":
        return {e.cdef(c).id: c for c in e.bz_tops(p)}
    return {e.cdef(c).id: c for c in e.zlist(zone, p)}


def _drive(e, stop, choose=None, play=None, yes_no=None, order=None, limit=800):
    """汎用ドライバ（第268弾のものを流用）。"""
    for _ in range(limit):
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "choose_evo_source":
            e.answer([0])
            if stop(e):
                return
            continue
        if kind == "choose_cards" and choose is not None:
            ans = choose(e, d)
            if ans is not None:
                e.answer(ans)
                if stop(e):
                    return
                continue
        if kind == "main" and play is not None:
            ans = play(e, d)
            if ans is not None:
                e.answer(ans)
                if stop(e):
                    return
                continue
        if kind == "order_cards" and order is not None:
            ans = order(e, d)
            if ans is not None:
                e.answer(ans)
                if stop(e):
                    return
                continue
        if kind == "attack":
            if "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "block":
            if "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "pay_mana":
            e.answer([0])
        elif kind == "yes_no":
            e.answer([0])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if stop(e):
            return
    raise AssertionError("limit reached")


def _play_key(key, seen):
    """main で指定の play キーを1回出す play フック。"""
    def play(e, d):
        keys = [o["key"] for o in d["options"]]
        if key in keys and not seen.get("opt"):
            seen["opt"] = True
            return [keys.index(key)]
        return None
    return play


def _pick_target(e, d):
    """choose_cards の選択先を固定する。相手の場のクリーチャーを選ぶ出目5
    （ウィークン）は T741（パワー17000）を選び、-9000 しても 8000 で残って
    パワー値を検証できるようにする（T001 は 2000-9000 で0以下になり
    状態起因で破壊されてパワーが測れない）。それ以外は T001 を選ぶ。"""
    for want in ("T741", "T001"):
        idx = [i for i, o in enumerate(d["options"])
               if e.s.cards[o["cid"]].defn == want]
        if idx:
            return idx[:1]
    return None


def _gacha_done(n):
    """ガチャが n 回ぶん解決し終えたら止める（タスクが消え、公開記録が n 件）。"""
    def stop(e):
        recs = [r for r in e.s.pub if r["kind"] == "gacha"]
        return (len(recs) == n
                and not any(t.get("t") == "gacha" for t in e.s.tasks))
    return stop


def _snap(e):
    """出目の署名になる局面の切り取り。"""
    t001 = _by_defn(e, "bz", 0).get("T001")
    opp_t741 = _by_defn(e, "bz", 1).get("T741")
    return {
        "mana": len(e.zlist("mana", 0)),
        "hand": len(e.zlist("hand", 0)),
        "deck": len(e.zlist("deck", 0)),
        "bz0": _defns(e, "bz", 0),
        "bz1": _defns(e, "bz", 1),
        "grave0": _defns(e, "graveyard", 0),
        "grave1": _defns(e, "graveyard", 1),
        "opp_hand": len(e.zlist("hand", 1)),
        "opp_power": e.chars_ro(opp_t741)["power"] if opp_t741 is not None else None,
        "breaks": e.chars_ro(t001)["breaks_add"] if t001 is not None else 0,
    }


# ---------- parse / validation ----------

def test_integration_dokindam_protos_parse():
    rules = load_rules()
    t1755 = rules.cards["T1892"]
    assert t1755.abilities == [{"kind": "trigger",
                                 "when": {"event": "move", "to": "bz", "subject": "self"},
                                 "effect": [{"op": "gacha", "kind": "dokindam", "times": 1}]}]
    assert rules.cards["T1893"].spell == [{"op": "gacha", "kind": "dokindam", "times": 2}]
    base = {"id": "TX", "name": "x", "types": ["creature"],
            "civs": ["fire"], "cost": 3, "power": 1000, "races": ["テスト"],
            "abilities": [{"kind": "trigger",
                           "when": {"event": "move", "to": "bz", "subject": "self"},
                           "effect": [{"op": "gacha", "kind": "dokindam", "times": 1}]}]}
    parse_card(dict(base), TABLES)
    with pytest.raises(DefError):
        bad = dict(base)
        bad["abilities"] = [{"kind": "trigger",
                             "when": {"event": "move", "to": "bz", "subject": "self"},
                             "effect": [{"op": "gacha", "kind": "dokidoki", "times": 1}]}]
        parse_card(bad, TABLES)
    with pytest.raises(DefError):
        bad = dict(base)
        bad["abilities"] = [{"kind": "trigger",
                             "when": {"event": "move", "to": "bz", "subject": "self"},
                             "effect": [{"op": "gacha", "times": 1}]}]
        parse_card(bad, TABLES)


# ---------- 6出目すべて（seed を振って網羅） ----------

def _run_once(rules, seed):
    """T1892 を出し、ガチャ1回を解決して (出目, 解決後の局面) を返す。"""
    e = setup(rules, {"hand": ["T1892"], "bz": ["T001"], "mana": ["T005", "T005", "T001"],
                       "graveyard": ["T001"]},
              {"bz": ["T001", "T741"], "hand": ["T001", "T001"]}, seed=seed)
    seen = {}
    _drive(e, _gacha_done(1), choose=_pick_target, play=_play_key("play:T1892", seen))
    assert seen["opt"]
    recs = [r for r in e.s.pub if r["kind"] == "gacha"]
    assert len(recs) == 1
    roll = recs[0]["result"]
    assert 1 <= roll <= 6
    assert recs[0]["name"] == _NAMES[roll]
    assert recs[0]["player"] == 0
    assert recs[0]["viewers"] == [0, 1]
    return roll, _snap(e)


def test_gacha_dokindam_sweep_all_six_outcomes(rules):
    """seed を変えて1回ガチャを回し、6出目すべてが出て、それぞれの効果が
    対応する局面変化になることを確かめる。"""
    expected = {
        1: {"mana": 3, "hand": 0, "deck": 12, "bz0": ["T001", "T1892"],
            "bz1": ["T001", "T741"], "grave0": ["T001", "T001", "T001", "T001"],
            "grave1": [], "opp_hand": 2, "opp_power": 17000, "breaks": 0},
        2: {"mana": 3, "hand": 1, "deck": 14, "bz0": ["T001", "T1892"],
            "bz1": ["T001", "T741"], "grave0": ["T001"],
            "grave1": [], "opp_hand": 2, "opp_power": 17000, "breaks": 0},
        3: {"mana": 3, "hand": 1, "deck": 15, "bz0": ["T001", "T1892"],
            "bz1": ["T001", "T741"], "grave0": [],
            "grave1": [], "opp_hand": 2, "opp_power": 17000, "breaks": 0},
        4: {"mana": 3, "hand": 0, "deck": 15, "bz0": ["T001", "T1892"],
            "bz1": ["T001", "T741"], "grave0": ["T001"],
            "grave1": ["T001"], "opp_hand": 1, "opp_power": 17000, "breaks": 0},
        5: {"mana": 3, "hand": 0, "deck": 15, "bz0": ["T001", "T1892"],
            "bz1": ["T001", "T741"], "grave0": ["T001"],
            "grave1": [], "opp_hand": 2, "opp_power": 8000, "breaks": 0},
        6: {"mana": 3, "hand": 0, "deck": 15, "bz0": ["T001", "T001", "T1892"],
            "bz1": ["T001", "T741"], "grave0": [],
            "grave1": [], "opp_hand": 2, "opp_power": 17000, "breaks": 0},
    }
    seen = {}
    for seed in range(1, 49):
        roll, snap = _run_once(rules, seed)
        assert snap == expected[roll], (seed, roll, snap)
        seen[roll] = seen.get(roll, 0) + 1
    assert sorted(seen) == [1, 2, 3, 4, 5, 6], seen


# ---------- 複数回 ----------

def test_gacha_dokindam_spell_times_two(rules):
    """呪文で2度回す: 公開記録が2件、呪文は墓地へ、ガチャタスクは残らない。"""
    e = setup(rules, {"hand": ["T1893"], "bz": ["T001"], "mana": ["T005", "T005", "T005", "T001"]},
              {"bz": ["T001", "T001", "T741"]})
    seen = {}
    _drive(e, _gacha_done(2), choose=_pick_target, play=_play_key("play:T1893", seen))
    assert seen["opt"]
    recs = [r for r in e.s.pub if r["kind"] == "gacha"]
    assert len(recs) == 2
    assert all(1 <= r["result"] <= 6 for r in recs)
    assert all(r["name"] == _NAMES[r["result"]] for r in recs)
    assert "T1893" in _defns(e, "graveyard", 0)
    assert not any(t.get("t") == "gacha" for t in e.s.tasks)
    d = e.advance()
    assert d is not None  # 対局は続く
