"""再変換ラウンド501（第467弾
opponent_creature_entry_limit_two_per_turn）の
記録テスト。

- 新規登録2件（ファミリー完全解消）:
  - dm26ex1-n017 冥土人形クリン・ラビィ（partial の
    無い未試行 raw 行のため**全面構築**＝提出形が
    そのまま完成形。書かれた形で abilities は
    ジャストダイバー trigger → 出場ドロー trigger
    〔once_per_turn〕→ static enter_limit の3件、
    keywords なし、text は公式全文、alias
    dm26ex1-secn017 は validate が source.aliases
    に自動付与）
  - dm26ex2-019 ワダエビノミコト（同上。書かれた
    形で abilities はジャストダイバー trigger →
    static enter_limit の2件、keywords
    [g_strike]、alias なし）
- alias 畳み込み0件・stale クリーンアップ0件・
  差し戻し0件（対象行は reason が無い素行のため
  reopen の出力は0件が正常〔ラウンド423・428・
  450・451の実測どおり〕で、submit が登録成功時に
  rejects から両行を除去したことを実測確認）。
- converted 10,458→10,460 / rejects
  1,848→1,846、canonical 重なり0・漏れ0。

実挙動は登録カード自身で固定する（第467弾本体の
シナリオで発生源を proto T1288/T1289 から登録
カードに差し替えたもの）。tests.conftest は
import しない（第319弾以降の作法）。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_rules  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from tests import _conv_cache  # noqa: E402
from tests.test_vocab_pilot467 import (  # noqa: E402
    FORM_A, FORM_B, _build, _bz_count, _drive, _summoner)

CONVERTED = cardstore.converted_path(DATA)
REJECTS = Path(__file__).parent.parent / "data" / "cards" / "raw" / "rejects.jsonl"
GAP = "opponent_creature_entry_limit_two_per_turn"
A = "dm26ex1-n017"
B = "dm26ex2-019"
ALIAS_A = "dm26ex1-secn017"


@pytest.fixture(scope="module")
def rules():
    return load_rules()


def _reject_rows():
    out = {}
    for line in open(REJECTS, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            out[r["id"]] = r
    return out


def test_round501_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    # ファミリー完全解消: gaps == [本 gap] の行は残らない
    fam = sorted(rid for rid, r in rej.items()
                 if (r.get("gaps") or []) == [GAP])
    assert fam == []
    assert A not in rej and B not in rej  # 漏れ0
    for cid, form in ((A, FORM_A), (B, FORM_B)):
        a = _conv_cache.find(CONVERTED, cid)
        assert a is not None
        reg = {k: v for k, v in a.items() if k != "source"}
        assert reg == {"id": cid, **form}  # 登録形 == 提出形
        assert a["text"] == form["text"]   # text は公式全文
        assert not (a.get("source") or {}).get("unsupported")
        assert canon_id(cid) == cid
    a = _conv_cache.find(CONVERTED, A)
    # 書かれた形で abilities は trigger → trigger → static の3件
    assert [x["kind"] for x in a["abilities"]] == \
        ["trigger", "trigger", "static"]
    assert a["abilities"][1]["once_per_turn"] is True
    assert "keywords" not in a
    assert (a.get("source") or {}).get("aliases") == [ALIAS_A]
    assert aliases_for(a["name"], A) == [ALIAS_A]
    assert canon_id(ALIAS_A) == A
    b = _conv_cache.find(CONVERTED, B)
    # 書かれた形で abilities は trigger → static の2件
    assert [x["kind"] for x in b["abilities"]] == ["trigger", "static"]
    assert b["keywords"] == ["g_strike"]
    assert not (b.get("source") or {}).get("aliases")


# ---------- 実挙動（登録カード） ----------

def test_registered_enter_limit_read(rules):
    """_enter_limit は相手の場の登録カード（n017）から
    2 を返し、発生源の持ち主自身には効かない。"""
    e = _build(rules, {"deck": ["T001"] * 15},
               {"bz": [A], "deck": ["T001"] * 15})
    assert e.s.active == 0
    assert e._enter_limit(0) == 2
    assert e._enter_limit(1) is None


def test_registered_limit_two_summons_per_turn(rules):
    """登録カード（019型）がある時、自分のターンに
    3体目は提示されず、次の自分のターンには再び
    出せる。"""
    e = _build(rules,
               {"hand": ["T001"] * 3, "mana": ["T001"] * 8,
                "deck": ["T001"] * 15},
               {"bz": [B], "deck": ["T001"] * 15})
    on_main, seen = _summoner("T001")
    _drive(e, on_main, stop_turn=3)
    turn1 = [play for t, play in seen if t == 1]
    assert turn1 and all("play:T001" in play for play in turn1)
    assert len(turn1) == 2  # 2体で打ち止め
    turn3 = [play for t, play in seen if t == 3]
    assert turn3 and "play:T001" in turn3[0]  # 次のターンで回復
    assert _bz_count(e, 0, "T001") >= 3


def test_registered_limit_controller_not_limited(rules):
    """発生源の持ち主自身は制限されない: 登録カード
    （019）を出した側は自分のターンに3体とも
    召喚できる。"""
    e = _build(rules, {"deck": ["T001"] * 15},
               {"bz": [B], "hand": ["T001"] * 3,
                "mana": ["T001"] * 6, "deck": ["T001"] * 15})

    def on_main(e, d, keys):
        if d.get("player") != 1 or e.s.turn != 2:
            return None
        hit = [i for i, k in enumerate(keys)
               if k.startswith("play:T001")]
        return [hit[0]] if hit else None

    _drive(e, on_main, stop_turn=2)
    assert _bz_count(e, 1, "T001") == 3


def _summon_registered_and_watch(rules):
    """登録カード（n017）を召喚し（ドローは断る）、
    ターン境界ごとに permits の状態を記録する
    （第467弾本体の _summon_1288_and_watch の
    登録カード版）。"""
    e = _build(rules,
               {"hand": [A], "mana": [A] * 3,
                "bz": ["T001"], "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    watch = {}
    cid = None
    ctrl = None
    for _ in range(3000):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if cid is None:
            hit = [c for c in e.bz_tops(0)
                   if e.cdef(c).id == A]
            if hit:
                cid = hit[0]
                ctrl = next(c for c in e.bz_tops(0)
                            if e.cdef(c).id == "T001")
        if cid is not None:
            watch[e.s.turn] = (
                e.permits(cid, "be_chosen"),
                e.permits(cid, "be_attacked"),
                e.permits(ctrl, "be_chosen"),
                e.permits(ctrl, "be_attacked"))
        if d["kind"] == "main" and d.get("player") == 0 \
                and e.s.turn == 1:
            hit = [i for i, k in enumerate(keys)
                   if k.startswith(f"play:{A}")]
            if hit:
                e.answer([hit[0]])
                continue
        if "no" in keys:  # ドロー誘発は断って観察に専念
            e.answer([keys.index("no")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        if e.s.turn >= 3 and cid is not None and 3 in watch:
            break
    assert cid is not None
    return watch


def test_registered_just_diver(rules):
    """ジャストダイバー（登録カード n017）: 出た
    ターンは相手に選ばれず攻撃されず、相手ターンを
    またいで続き、次の自分のターンのはじめに
    切れる。対照の T001 は常時選べる。"""
    watch = _summon_registered_and_watch(rules)
    assert watch[1][0] is False and watch[1][1] is False
    assert watch[2][0] is False and watch[2][1] is False
    assert watch[3][0] is True and watch[3][1] is True
    for t in (1, 2, 3):
        assert watch[t][2] is True and watch[t][3] is True


def _draw_run_registered(rules, answer_yes):
    """登録カード（n017）と他のデスパペット
    （T691）を召喚し、yes_no 判断の出現ターンと
    手札枚数を記録する（第467弾本体の _draw_run の
    登録カード版）。"""
    e = _build(rules,
               {"hand": [A, "T691", "T691"],
                "mana": [A] * 3 + ["T691"] * 5,
                "deck": ["T001"] * 15},
               {"deck": ["T001"] * 15})
    prompts = []
    hand_end = {}

    def on_main(e, d, keys):
        if d.get("player") != 0:
            return None
        for want in (A, "T691"):
            hit = [i for i, k in enumerate(keys)
                   if k.startswith(f"play:{want}")]
            if hit:
                return [hit[0]]
        return None

    for _ in range(3000):
        d = e.advance()
        if d is None:
            break
        keys = [o["key"] for o in d["options"]]
        if d["kind"] == "main":
            ans = on_main(e, d, keys)
            if ans is not None:
                e.answer(ans)
                continue
        if "yes" in keys and "no" in keys:
            prompts.append(e.s.turn)
            e.answer([keys.index("yes" if answer_yes else "no")])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
        hand_end[e.s.turn] = len(e.zlist("hand", 0))
        if e.s.turn > 3:
            break
    return prompts, hand_end


def test_registered_draw_trigger_once_per_turn(rules):
    """出場ドロー誘発（登録カード n017）: 自分が
    出た時にも誘発し、各ターン1度だけ（同じ
    ターンの他のデスパペットでは誘発しない）、
    次の自分のターンには再び誘発する。yes で
    引くと手札が増え、no では増えない。"""
    prompts_yes, hand_yes = _draw_run_registered(rules, True)
    prompts_no, hand_no = _draw_run_registered(rules, False)
    assert prompts_yes == [1, 3]
    assert prompts_no == [1, 3]
    assert hand_yes[3] == hand_no[3] + 2
