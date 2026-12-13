"""到達の律速を自動で見つける（デッキ・入口を問わない）。
reach_bound の結果 rows（seed ごとの到達ターン）と、同じ seed の開幕配置（手札5枚＋山札の並び）を突き合わせ、
入口 M の各条件（札・ゾーン）について「その札が最初に手に入る位置」が到達の早さとどれだけ関係するかを出す。
  find_bottlenecks(rules, entry, deck, rows, fast_turn=5) -> [{name, zone, need, copies, p_in_opening, pos_fast, pos_slow, gap}]
gap が大きい札ほど、引けるかどうかが到達の速さを決めている（律速）。copies が上限(4)なら枚数では補えず、供給手段（ミル等）を足す対象になる。"""
from __future__ import annotations

from statistics import mean

from ..engine import Engine


def _first_pos(eng, name: str) -> int | None:
    """手札→山札の順に数えた最初の位置（手札の札は 0〜）。無ければ None。"""
    s = eng.s
    order = list(eng.zlist("hand", 0)) + list(eng.zlist("deck", 0))
    for i, c in enumerate(order):
        d = s.cards[c].defn
        if name in (d, eng.rules.cards[d].id):
            return i
    return None


def find_bottlenecks(rules, ls, deck, rows, *, fast_turn: int = 5, opp_deck=None) -> list[dict]:
    need: dict[tuple, int] = {}
    for p in ls.minimal:
        nm = p.match.get("name")
        if nm:
            need[(nm, p.zone)] = max(need.get((nm, p.zone), 0), p.n)
    pos = {k: {"fast": [], "slow": []} for k in need}
    for r in rows:
        sd = r["seed"]
        e = Engine.new_game(rules, [list(deck), list(opp_deck or ["T001"] * 40)], sd, sd % 2)
        fast = bool(r["reached"] and r["own_turn"] <= fast_turn)
        for (nm, z) in need:
            p = _first_pos(e, nm)
            pos[(nm, z)]["fast" if fast else "slow"].append(40 if p is None else p)
    out = []
    for (nm, z), n in need.items():
        f, s = pos[(nm, z)]["fast"], pos[(nm, z)]["slow"]
        allp = f + s
        out.append({"name": nm, "zone": z, "need": n, "copies": sum(1 for c in deck if c == nm),
                    "p_in_opening": round(sum(x < 5 for x in allp) / max(len(allp), 1), 3),
                    "n_fast": len(f), "pos_fast": round(mean(f), 1) if f else None,
                    "pos_slow": round(mean(s), 1) if s else None,
                    "gap": round(mean(s) - mean(f), 1) if f and s else None})
    return sorted(out, key=lambda x: -(x["gap"] if x["gap"] is not None else -99))
