"""ループの部品を、同じ役割の別の札に置き換えて回帰が残るかを測る（2026-11-28、札名に依存しない）。

役割 = 札の効果データの特徴の集合 {(誘発の種類, op, 触るゾーン)}。置換候補 = 特徴が元の札を含み（superset）、
文明が元の札の文明に収まり、コストが元以下の札。候補の1枚ずつを、最小盤面の元の札と入れ替えて find_loop（合成手）で
回帰を求める。回帰が残れば「同じ役割の置き換えが効く」＝入口を安く・別の経路で揃える余地。
  python -c "from dmsim.discovery import substitute as S; ..."（tools/substitute.py が窓口）
"""
from __future__ import annotations

from ..search.api import compose as C
from . import basebuild as B
from . import minboard as MB

KEEP_KINDS = ("trigger", "replace", "static")


def _walk(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from _walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from _walk(v)


def _zones(sel) -> str:
    z = sel.get("zone") if isinstance(sel, dict) else None
    return "/".join(sorted(z)) if isinstance(z, list) else str(z)


def signature(raw: dict) -> frozenset:
    out = set()
    for a in raw.get("abilities", []) or []:
        if not isinstance(a, dict) or a.get("kind") not in KEEP_KINDS:
            continue
        w = a.get("when") or {}
        trig = (a.get("kind"), str(w.get("event") or ""), str(w.get("to") or ""))
        for d in _walk(a.get("effect") or a.get("mod") or a):
            if d.get("op"):
                out.add(trig + (d["op"], _zones(d.get("select")), str(d.get("to"))))
        if a.get("kind") == "static":
            out.add(trig + ("static", "", ",".join(sorted((a.get("mod") or {}).keys()))))
    return frozenset(out)


def substitutes(rules, part: str, raw: dict | None = None, *, max_cost: int | None = None, min_overlap: float = 1.0) -> list[str]:
    """part と同じ役割（特徴が min_overlap 以上含まれる）で、文明が収まり、コスト max_cost（既定 part 以下）以下の札。part 自身は除く。"""
    raw = raw if raw is not None else B._raw_cards(rules)
    p = rules.cards[part]
    sig = signature(raw[part])
    if not sig:
        return []
    mc = p.cost if max_cost is None else max_cost
    out = []
    for i, r in raw.items():
        c = rules.cards[i]
        if i == part or B._test(i) or B.missing_effect(c) or c.evolve_from or (c.cost or 0) > mc:
            continue
        if not set(c.civs) <= set(p.civs) | {"zero"} or sorted(c.types or []) != sorted(p.types or []):
            continue
        if len(sig & signature(r)) / len(sig) >= min_overlap:
            out.append(i)
    return sorted(out, key=lambda i: (rules.cards[i].cost or 0, i))


def loop_of(rules, bz: list[str], gy: list[str], origin_card: str, *, ident: str = "subst", seed: int = 1, **find) -> dict:
    """盤面（場・墓地）から、origin_card の攻撃を起点に合成手で回帰を求める。戻り: find_loop の結果（kind, laps…）。"""
    from ..eval import loop_entry as LE
    from .submit import REPO, build_entry
    ids = list(dict.fromkeys(bz + gy))
    ep, dp = build_entry(rules, id=ident, name=ident, core=[{"id": i} for i in ids], bz=bz, graveyard=gy)
    try:
        e = LE.build(rules, LE.load(f"auto/{ident}"), seed)
    finally:
        (REPO / ep).unlink(missing_ok=True)
        (REPO / dp).unlink(missing_ok=True)
    while (d := e.advance()) is not None and d["kind"] != "attack":
        ks = [o["key"] for o in d["options"]]
        e.answer([ks.index("pass") if "pass" in ks else 0])
    if d is None:
        return {"kind": "none"}
    return C.find_loop(e, f"attack:{origin_card}:player", **{"laps_max": 3, "max_nodes": 1500, "tries": 3, **find})


def try_all(rules, bz: list[str], gy: list[str], origin_card: str, *, parts=None, log=None, min_overlap: float = 0.6, **find) -> dict:
    """bz の各部品（origin_card 以外、既定は全部）を役割の同じ候補に替えて回帰を測る。
    戻り: {元: {"base": kind, "ok": [候補ID], "tested": n}}。"""
    raw = B._raw_cards(rules)
    base = loop_of(rules, bz, gy, origin_card, **find)
    res = {"__base__": base["kind"]}
    if base["kind"] not in MB.LOOP_KINDS:
        return res
    for part in (parts or [i for i in bz if i != origin_card]):
        ok, n = [], 0
        for s in substitutes(rules, part, raw, min_overlap=min_overlap):
            n += 1
            r = loop_of(rules, [s if i == part else i for i in bz], gy, origin_card, **find)
            if log:
                log(f"  {part} → {s} {rules.cards[s].name}: {r['kind']}")
            if r["kind"] in MB.LOOP_KINDS:
                ok.append(s)
        res[part] = {"ok": ok, "tested": n}
    return res
