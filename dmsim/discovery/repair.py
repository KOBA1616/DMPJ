"""閉路が閉じない時に、ずれた成分を戻せる効果を持つ札を、追加部品の候補として探す。

起点と周の後の成分（search.cycles.components）を比べ、札の名前ごとに「どのゾーンで増え、どのゾーンで減ったか」を出す。
増えたゾーン src から減ったゾーン dst へ札を動かす効果（move の select.zone=src, to=dst）を持つ札が戻す候補。札の名前は使わない。"""
from __future__ import annotations

from collections import Counter

ZONE_OF = {"board": "bz", "graveyard": "graveyard", "hand": "hand", "mana": "mana", "deck_multiset": "deck"}


def flows(a: dict, b: dict) -> list[tuple[str, str, int]]:
    """起点 a から後 b で、増えたゾーン（余り）から減ったゾーン（不足）へ戻す必要がある札の枚数: [(src, dst, 枚数)]。
    札の名前ごとに、不足したゾーンと余ったゾーンを1対1で結ぶ。"""
    delta: dict[str, Counter] = {}
    for comp, z in ZONE_OF.items():
        c = Counter(b[comp]) - Counter(a[comp])
        d = Counter(a[comp]) - Counter(b[comp])
        for name, n in c.items():
            delta.setdefault(name, Counter())[z] += n
        for name, n in d.items():
            delta.setdefault(name, Counter())[z] -= n
    out: Counter = Counter()
    for name, zs in delta.items():
        extra = [(z, n) for z, n in zs.items() if n > 0]
        lack = [(z, -n) for z, n in zs.items() if n < 0]
        for (sz, sn) in extra:
            for (dz, dn) in lack:
                k = min(sn, dn)
                if k > 0:
                    out[(sz, dz)] += k
                    sn -= k
    return [(s, d, n) for (s, d), n in out.items()]


def _moves(ops):
    for op in ops or []:
        if not isinstance(op, dict):
            continue
        if op.get("op") == "move":
            yield op
        for v in op.values():
            if isinstance(v, list):
                yield from _moves(v)


def restoring_cards(rules, a: dict, b: dict) -> list[dict]:
    """ずれた成分を戻せる効果を持つ札の候補。戻り: [{card, src, dst, need}]（必要な枚数が多い順）。"""
    out = []
    for src, dst, need in sorted(flows(a, b), key=lambda x: -x[2]):
        for cid, d in rules.cards.items():
            for ab in [x for f in [d] + list(getattr(d, "faces", []) or []) for x in f.abilities]:
                for op in _moves(ab.get("effect")):
                    sel = op.get("select") or {}
                    if isinstance(sel, dict) and sel.get("zone") == src and op.get("to") == dst:
                        out.append({"card": cid, "src": src, "dst": dst, "need": need})
                        break
                else:
                    continue
                break
    return out
