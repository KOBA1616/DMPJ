"""偶然の分岐（分布方式の共通部品、docs/hidden-info-design.md の E3）。

自分の手に答えて次の自分の決定まで進めた時に、見えない札（山札・盾）が新しく見えたら、それを偶然の結果とみなし、
残り札の分布 belief.Pool から「何が見えたか」を確率つきで分けて返す。引く・めくる・山札から墓地へ置く・盾が手札に来る・割った盾、
のどれも「見えなかった cid が山札・盾から離れた、または次の選択肢に名前つきで出た」という1つの規則で扱う（効果の種類や札の名前は見ない）。
見せてすぐ戻すだけの札（選択肢に出ない）は分けない。判定は区域の cid だけを読むので、Rust で進めている局でも状態全体を作り直さない。
分け方の規則（どのデッキでも同じ）:
- 1枚: 種類ごとの確率（Pool.draw_dist）。多い順に branches-1 種はそのまま、残りの種類は1つにまとめ、中から確率に比例して1種を代表に引く。
- 2〜JOINT_MAX 枚: 同時分布は大きいので、Pool.sample で branches 通り引き、見えた中身が同じものはまとめる。
- それより多い（山札を全部見る等）: 見えない部分がほとんど残らないので1通り。
相手の手札は、相手が選んで出す札なので分けない（交換可能でない）。"""
from __future__ import annotations

import os
import random

from ..engine import Engine
from ..engine.view import inject_state, state_of, zone_of
from ..belief.pool import hidden_cids, pools

JOINT_MAX = 6
# 公平探索で見えない札をどう扱うかの既定。どちらも比べる相手と切り戻しのために選べる形で残す（docs/dcg-ai-survey-20261222.md §5）
# 勝ち切り（FairTurnSearch）: "dist"=確率分布方式（ここ）/ "vote"=従来（決定化ごとの多数決）。環境変数 DMSIM_FAIR_MODE
FAIR_MODE = os.environ.get("DMSIM_FAIR_MODE", "dist")
# M への到達（fair_reach）: "next"=次に引く1枚だけを種類の確率で分ける / "dist"=引く・めくる・盾から来る札を全部分ける（reachdist）。環境変数 DMSIM_REACH_MODE
REACH_MODE = os.environ.get("DMSIM_REACH_MODE", "dist")


def _ids(eng: Engine, z: str, p: int) -> list:
    f = getattr(eng, "zone_ids", None)
    r = f(z, p) if f is not None else None
    return zone_of(eng, z, p) if r is None else r


def _shown(eng: Engine, base: Engine, d: dict | None) -> set[int]:
    """eng では山札・盾にあり、base（1手後）で離れたか、次の選択肢に名前つきで出た cid。"""
    a = {c for p in (0, 1) for z in ("deck", "shield") for c in _ids(eng, z, p)}
    b = {c for p in (0, 1) for z in ("deck", "shield") for c in _ids(base, z, p)}
    named = {o["cid"] for o in (d or {}).get("options", ()) if "cid" in o and o.get("name") != "?"}
    return (a - b) | (named & a & b)


def _exchangeable(s, me: int, known) -> dict[int, list[int]]:
    """持ち主 -> 見えない山札・盾の cid（山札の上から順、盾は後）。"""
    return {o: [c for c in cs if s.cards[c].zone in ("deck", "shield")] for o, cs in hidden_cids(s, me, known).items()}


def _assign(st, owner_slots: list[int], want: dict[int, str]) -> None:
    """見えない位置 want（cid -> 定義ID）が指定の中身になるよう、同じ持ち主の見えない札どうしで中身を入れ替える。"""
    for cid, defn in want.items():
        if st.cards[cid].defn == defn:
            continue
        for o in owner_slots:
            if o not in want and st.cards[o].defn == defn or (o in want and o != cid and st.cards[o].defn == defn and want[o] != defn):
                a, b = st.mut_card(cid), st.mut_card(o)
                a.defn, b.defn = b.defn, a.defn
                break


def _outcomes(s, me: int, owner: int, slots: list[int], shown: list[int], branches: int, rnd: random.Random, known) -> list[tuple[float, dict]]:
    """見えた位置 shown の中身の候補 [(確率, {cid: 定義ID})]。先頭ほど確率が高い。"""
    pool = pools(s, me, known)[owner]
    if len(shown) == 1:
        dist = sorted(pool.draw_dist(), key=lambda x: (-x[1], x[0]))
        if len(dist) > branches:
            head, rest = dist[:branches - 1], dist[branches - 1:]
            w = sum(p for _, p in rest)
            head.append((rnd.choices([d for d, _ in rest], [p for _, p in rest])[0], w))
            dist = head
        return [(p, {shown[0]: d}) for d, p in dist]
    n = branches if len(shown) <= JOINT_MAX else 1
    got: dict[tuple, float] = {}
    for _ in range(n):
        full = dict(pool.sample(rnd))
        key = tuple(full[c] for c in shown)
        got[key] = got.get(key, 0.0) + 1.0 / n
    return sorted(((p, dict(zip(shown, k))) for k, p in got.items()), key=lambda x: (-x[0], tuple(x[1].values())))


def step(eng: Engine, choice, me: int, settle, branches: int, rnd: random.Random, known=()) -> list[tuple[float, Engine, dict | None]]:
    """eng（自分の決定待ち）で choice を答え、settle(e)->次の自分の決定 まで進めた結果を [(確率, 局面, 次の決定)] で返す。
    新しく見えた山札・盾の札が無ければ1通り。続けて見える札（引いた後の誘発でまた引く等）は、同じ一手の中では引き直した並びのまま。"""
    base = eng.clone()
    base.answer(choice)
    d = settle(base)
    if branches <= 1:
        return [(1.0, base, d)]
    moved = _shown(eng, base, d)
    if not moved:
        return [(1.0, base, d)]
    s0 = state_of(eng)
    before = _exchangeable(s0, me, known)
    # 自分の札を先に見る。両者の札が同時に見えた時は、自分の札で分ける（相手側は引き直した1通り）
    for owner in (me, 1 - me):
        shown = [c for c in before[owner] if c in moved]
        if shown:
            break
    else:
        return [(1.0, base, d)]
    out = []
    for p, want in _outcomes(s0, me, owner, before[owner], shown, branches, rnd, known):
        if all(s0.cards[c].defn == x for c, x in want.items()):
            out.append((p, base, d))
            continue
        e = eng.clone()
        st = state_of(e).clone()
        _assign(st, before[owner], want)
        inject_state(e, st)
        e.answer(choice)
        out.append((p, e, settle(e)))
    return out


def merge_hidden(eng: Engine, d: dict, cands: list) -> list:
    """見えない札どうしの選択（どの盾か等、選択肢の名前が "?"）は、中身を知らないので1つにまとめる。数や見えている札が違う候補は残す。"""
    opts = d["options"]
    if len(cands) < 2 or not any(o.get("name") == "?" and "cid" in o for o in opts):
        return cands
    cs = getattr(eng, "card_sig", None)

    def sig(i):
        o = opts[i]
        if o.get("name") != "?" or "cid" not in o:
            return ("=", o["key"], 0)
        r = cs(o["cid"]) if cs is not None else None
        return ("?", o["key"], len(r[1]) if r is not None else len(state_of(eng).cards[o["cid"]].under))
    out, seen = [], set()
    for ch in cands:
        k = tuple(sorted(sig(i) for i in ch))
        if k not in seen:
            seen.add(k)
            out.append(ch)
    return out
