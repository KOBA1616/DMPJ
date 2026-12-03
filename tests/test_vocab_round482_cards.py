"""再変換ラウンド482（第448弾 end_of_attack_effect）の記録テスト。

- 新規登録1件: dm25ex2-094 鬼星の絆 ウコン丸＆サコン丸
  （提出形は partial の骨格〔名称・文明・コスト3・
  パワー4000・種族・マナ1、keywords [blocker]、
  text は公式全文〕に第448弾の確立形 abilities
  3件〔攻撃誘発＋ブロック誘発〔いずれもタマシード
  不在の if つき delayed_trigger で攻撃終了時に
  自壊〕＋デモニオ召喚コスト軽減 static
  {cost: -1}、cost_min 無し〕を足し、unsupported
  を外したもの。登録形は提出形と完全一致
  〔source 以外の全フィールド〕、abilities は
  書かれた形で3件ちょうど、keywords [blocker]、
  text は公式全文）。
- 補完あり: abilities のみ（partial の text は
  既に公式全文と同一のため text の補完は無い）。
- alias 畳み込み0件（alias dmrp22-060 /
  promoy21-018 は独自行が無く、登録時に
  source.aliases へ validate が自動付与したのみ。
  正本判定: 対象 id と alias 2件を real /
  real_akashic / real_vocab / real_zone / proto /
  converted と照合し登録なし〔proto のヒットは
  T1239 の notes 内参照のみ〕、identity 実測で
  canon は両 alias とも対象自身、
  aliases_for = [dmrp22-060, promoy21-018]）。
- stale クリーンアップ0件・差し戻し0件
  （reopen〔end_of_attack_effect〕の出力は
  対象1件ちょうど＝巻き込みなし。
  end_of_attack_effect は完全解消）。
- converted 10,428→10,429 / rejects 1,883→1,882、
  canonical 重なり0・漏れ0。
- dm02-046 の stale 行・dm14-073 の既存データ
  負債・schema.py の turn_count への from 同期
  漏れ（第387弾で観察）・distinct_type_count の
  count_spec 未同期（第405弾で観察）は本ラウンド
  でも触っていない。
- s_trigger_suppression（dm28-025 / dm27-051）は
  113.6a 移植の別工程が済むまで対象にしない。

実挙動は登録カード自身で固定する。ドライバは
第448弾本体と同形（対象を proto T1239 から登録
カードに差し替えたもの）で、tests.conftest は
import しない（第319弾以降の作法）。判別役は
既存 proto を流用: T189（タマシード）/ T004
（相手ブロッカー・パワー3000）/ T001（攻撃役・
パワー2000・非デモニオ）/ T826（デモニオ・
コスト5）/ T1240（デモニオ・コスト1＝下限0の
判別役）。
"""
import json
import os
from pathlib import Path

os.environ.pop("DMSIM_SKIP_CONVERTED", None)

import pytest  # noqa: E402
from dmsim.cards import cardstore  # noqa: E402
from dmsim.cards.defs import DATA, load_rules  # noqa: E402
from dmsim.cards.identity import aliases_for, canon_id  # noqa: E402
from dmsim.engine import scenario  # noqa: E402
from tests import _conv_cache  # noqa: E402
from tests.test_vocab_pilot448_cards import SUBMIT  # noqa: E402
from tests.test_vocab_pilot448 import NAME, TEXT  # noqa: E402

CONVERTED = cardstore.converted_path(DATA)
REJECTS = Path(__file__).parent.parent / "data" / "cards" / "raw" / "rejects.jsonl"
TARGET = "dm25ex2-094"
ALIASES = ["dmrp22-060", "promoy21-018"]
GAP = "end_of_attack_effect"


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


def test_round482_disposition():
    rej = _reject_rows()
    conv = _conv_cache.all_cards(CONVERTED)
    ids = {c["id"] for c in conv}
    assert not (ids & set(rej))          # canonical 重なり0
    fam = sorted(rid for rid, r in rej.items()
                 if GAP in (r.get("gaps") or []))
    assert fam == []                     # ファミリー完全解消
    assert TARGET not in rej             # 対象行は登録で解消（漏れ0）
    c = _conv_cache.find(CONVERTED, TARGET)
    assert c is not None
    reg = {k: v for k, v in c.items() if k != "source"}
    assert reg == SUBMIT                 # 登録形 == 提出形
    # abilities は書かれた形で3件ちょうど
    # （parse 時に blocker が static へ展開されて
    # 4件に見えるのは展開後の数え方）
    assert [a["kind"] for a in c["abilities"]] == \
        ["trigger", "trigger", "static"]
    assert c["keywords"] == ["blocker"]
    assert c["text"] == TEXT             # text は公式全文
    assert not (c.get("source") or {}).get("unsupported")
    assert sorted((c.get("source") or {}).get("aliases") or []) == ALIASES
    assert canon_id(TARGET) == TARGET
    for a in ALIASES:
        assert canon_id(a) == TARGET
    assert aliases_for(NAME, TARGET) == ALIASES
    # 判断待ちの stale 行には触っていない
    assert rej["dm02-046"]["gaps"] == ["destroy_self_after_attacking_player"]


# ---------- 実挙動ドライバ（第448弾本体と同形、対象は登録カード） ----------

def setup(rules, p0, p1=None, filler="T001", seed=1, deck_size=20):
    return scenario.build(rules, {"p0": p0, "p1": p1 or {},
                                  "filler": filler, "seed": seed,
                                  "deck_size": deck_size})


def _defns(e, zone, p):
    if zone == "bz":
        return sorted(e.cdef(c).id for c in e.bz_tops(p))
    return sorted(e.cdef(c).id for c in e.zlist(zone, p))


def _drive(e, attacker=None, blocker=None, stop_when=None, limit=1500):
    """汎用ドライバ（第319弾・第448弾本体と同型）。
    attacker（defn）でプレイヤーを攻撃し、blocker
    （defn）のブロック肢が現れたらブロックする。
    攻撃したターンの2つ先のターンまで進める。"""
    state = {"attacked": False, "attack_turn": None}
    for _ in range(limit):
        if stop_when is not None and stop_when(e):
            break
        if state["attacked"] and e.s.turn >= state["attack_turn"] + 2:
            break
        d = e.advance()
        assert d is not None, "game ended"
        kind = d["kind"]
        keys = [o["key"] for o in d["options"]]
        if kind == "attack":
            hit = [i for i, k in enumerate(keys)
                   if k == f"attack:{attacker}:player"]
            if hit and not state["attacked"]:
                state["attacked"] = True
                state["attack_turn"] = e.s.turn
                e.answer([hit[0]])
            elif "pass" in keys:
                e.answer([keys.index("pass")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "block":
            hit = [i for i, k in enumerate(keys)
                   if blocker and k.startswith(f"bz:{blocker}:")]
            if hit:
                e.answer([hit[0]])
            elif "no_block" in keys:
                e.answer([keys.index("no_block")])
            else:
                e.answer(list(range(d.get("min", 0))))
        elif kind == "declare_strigger":
            e.answer([])
        elif "pass" in keys:
            e.answer([keys.index("pass")])
        else:
            e.answer(list(range(d.get("min", 0))))
    return state


def _pay_cost(e, defn, zone="hand", p=0):
    cid = next(c for c in e.zlist(zone, p)
               if e.s.cards[c].defn == defn)
    return e.chars_ro(cid)["pay_cost"]


# ---------- 登録カード: 攻撃（タマシードなし → 自壊） ----------

def test_registered_attack_no_tamaseed_destroyed(rules):
    """登録カードが攻撃すると、タマシードが無ければ
    攻撃の後に破壊される。"""
    e = setup(rules, {"bz": [TARGET]}, {})
    st = _drive(e, attacker=TARGET)
    assert st["attacked"]
    assert TARGET in _defns(e, "graveyard", 0)
    assert TARGET not in _defns(e, "bz", 0)


def test_registered_attack_with_tamaseed_survives(rules):
    """登録カード: 自分のタマシード（T189）が場に
    あれば、攻撃しても攻撃の後に破壊されない。"""
    e = setup(rules, {"bz": [TARGET, "T189"]}, {})
    st = _drive(e, attacker=TARGET)
    assert st["attacked"]
    assert e.s.turn >= st["attack_turn"] + 2
    assert TARGET in _defns(e, "bz", 0)
    assert TARGET not in _defns(e, "graveyard", 0)


def test_registered_attack_blocked_no_tamaseed_destroyed(rules):
    """登録カードが攻撃し、相手ブロッカー（T004・
    パワー3000）とのバトルに勝っても、タマシードが
    無ければ攻撃の後に破壊される。"""
    e = setup(rules, {"bz": [TARGET]}, {"bz": ["T004"]})
    st = _drive(e, attacker=TARGET, blocker="T004")
    assert st["attacked"]
    assert "T004" in _defns(e, "graveyard", 1)   # バトルで相手が落ちる
    assert TARGET in _defns(e, "graveyard", 0)
    assert TARGET not in _defns(e, "bz", 0)


# ---------- 登録カード: ブロック（タマシードなし → 自壊） ----------

def test_registered_block_no_tamaseed_destroyed(rules):
    """登録カードがブロックし、バトルに勝っても、
    タマシードが無ければその攻撃の後に破壊される。"""
    e = setup(rules, {"bz": [TARGET]}, {"bz": ["T001"]})
    st = _drive(e, attacker="T001", blocker=TARGET,
                stop_when=lambda e: TARGET in _defns(e, "graveyard", 0))
    assert st["attacked"]
    assert "T001" in _defns(e, "graveyard", 1)   # 攻撃側はバトルで落ちる
    assert TARGET in _defns(e, "graveyard", 0)   # 勝ったブロッカーも自壊
    assert TARGET not in _defns(e, "bz", 0)


def test_registered_block_with_tamaseed_survives(rules):
    """登録カード: 自分のタマシード（T189）が場に
    あれば、ブロックしてバトルに勝っても
    破壊されない。"""
    e = setup(rules, {"bz": [TARGET, "T189"]}, {"bz": ["T001"]})
    st = _drive(e, attacker="T001", blocker=TARGET)
    assert st["attacked"]
    assert "T001" in _defns(e, "graveyard", 1)   # 攻撃側はバトルで落ちる
    assert TARGET in _defns(e, "bz", 0)
    assert TARGET not in _defns(e, "graveyard", 0)


def test_registered_no_attack_no_destroy(rules):
    """登録カード: 攻撃もブロックもしなければ、
    ターンが終わっても破壊されない。"""
    e = setup(rules, {"bz": [TARGET]}, {})
    for _ in range(400):
        if e.s.turn >= 2:
            break
        d = e.advance()
        assert d is not None
        keys = [o["key"] for o in d["options"]]
        if "pass" in keys:
            e.answer([keys.index("pass")])
        elif d["kind"] == "declare_strigger":
            e.answer([])
        else:
            e.answer(list(range(d.get("min", 0))))
    assert TARGET in _defns(e, "bz", 0)
    assert TARGET not in _defns(e, "graveyard", 0)


# ---------- 登録カード: デモニオの召喚コスト軽減（下限0） ----------

def test_registered_cost_reduction_demonio(rules):
    """登録カードが場にいれば、手札のデモニオの
    召喚コストが1少なくなる。T826（コスト5→4）、
    T1240（コスト1→0）。非デモニオの T001
    （コスト2）は変わらない。"""
    e = setup(rules, {"bz": [TARGET],
                      "hand": ["T826", "T1240", "T001"]}, {})
    assert _pay_cost(e, "T826") == 4
    assert _pay_cost(e, "T1240") == 0   # 下限0: cost_min 省略の確立形
    assert _pay_cost(e, "T001") == 2


def test_registered_cost_reduction_without_source(rules):
    """登録カードが場に無ければ、手札のデモニオは
    元のコストのまま。"""
    e = setup(rules, {"hand": ["T826", "T1240", "T001"]}, {})
    assert _pay_cost(e, "T826") == 5
    assert _pay_cost(e, "T1240") == 1
    assert _pay_cost(e, "T001") == 2
