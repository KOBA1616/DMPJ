"""自動探索（発見側）の出力 → 候補 dict → run_candidate（pipeline.py）への取り込み口（S5、2026-11-28）。

発見側の出力は形がいくつかある。ここで「札の並び＋置き方」の候補 dict（pipeline.run_candidate の入力）へそろえる:
  - 部品探索の行（hunt_pipeline の results/measured_passed・hunt_latest.yaml の rows）: {cards, layout: "cycle"|"double"|"bz_spell"|"bz", …}
  - 部品（Base）/ 三角（Triple）の dict: {cards | base+win, layout: {札: zone}, grave: [filter]}（triples/bases.json の bases）
  - 直接つながる2枚組（synergy_hunt）: {a, b}
  - 札 ID だけ: {cards: [...]}
置き方は triples.layouts / entry_spec と同じ規則で決める（札の ID・名前は書かない）。登録簿へ書くのは verify.register だけ
（run_candidate 経由）。凡庸な札を除く判断は発見側（pick / peaky）の担当で、ここでは足切りしない。
"""
from __future__ import annotations

import hashlib
from collections import Counter

from . import triples as X
from .pipeline import run_candidate


def cards_of(row: dict) -> list[str]:
    """行から札 ID の並び（重複なし・順序保持）を取る。"""
    if row.get("cards"):
        ids = list(row["cards"])
    elif row.get("a") and row.get("b"):
        ids = [row["a"], row["b"]]
    elif row.get("base"):
        ids = list(row["base"]) + ([row["win"]] if row.get("win") else [])
    else:
        raise ValueError(f"札の並びが読めない行: {sorted(row)}")
    return list(dict.fromkeys(ids))


def cand_id(ids: list[str]) -> str:
    return "auto_" + hashlib.blake2b("+".join(sorted(ids)).encode(), digest_size=5).hexdigest()


def candidate_of(rules, row: dict, *, bases: dict | None = None, layout: str | None = None, mana: int = 5, seed: int = 1) -> dict:
    """発見側の1行 → run_candidate に渡す候補 dict。
    bases: {tuple(sorted(cards)): Base 風 dict}。行に置き方（layout の dict・grave）が無いとき、ここから引く。
    layout: 置き方の名前（cycle / bz_spell / bz / double）。省略は行の layout が文字列ならそれ、無ければ cycle。"""
    ids = cards_of(row)
    src = dict(row)
    b = (bases or {}).get(tuple(sorted(ids)))
    if b:
        src = {**b, **{k: v for k, v in row.items() if v not in (None, "", [], {})}}
    lay = src.get("layout")
    name = layout or (lay if isinstance(lay, str) else "cycle")
    base = X.Base(cards=ids, names=list(src.get("names") or ids), gains={}, has_win=False, unknown=0, turn=None,
                  layout=dict(lay) if isinstance(lay, dict) else (dict(src["base_layout"]) if src.get("base_layout") else {}),
                  grave=list(src.get("grave") or []))
    lo = next((x for x in X.layouts(rules, base) if x["name"] == name), None) or \
        {"name": "cycle", "parts": ids, "layout": dict(base.layout), "extra": []}
    deck = X.deck_of(rules, ids)
    p0 = X.entry_spec(rules, deck, lo["parts"], mana, seed, lo["layout"], base.grave)["p0"]
    placed = Counter(lo["parts"])
    bz = [i for i in lo["parts"] if i in p0["bz"]]
    hand = [i for i in lo["parts"] if i not in bz and placed[i] and i in p0["hand"]]
    gy = [i for i in p0["graveyard"]]
    cid = cand_id(ids)
    return {"id": cid if name == "cycle" else f"{cid}_{name}", "name": "＋".join(src.get("names") or ids)[:120],
            "core": [{"id": i, "role": "部品"} for i in ids], "bz": bz, "hand": hand, "graveyard": gy, "mana": mana,
            "origin": src.get("origin"), "note": f"自動探索の取り込み（置き方 {name}）"}


def stage_of(rep: dict) -> tuple[bool, bool]:
    """(段1: ループが見つかり証明書ができた, 段2: 登録簿の検証に通った)。"""
    ev = rep.get("evidence")
    return rep["stage"] in ("certified", "registered"), bool(ev is not None and ev.passed)


def run_rows(rules, rows: list[dict], *, bases: dict | None = None, layouts=("cycle",), log=None, **kw) -> dict:
    """行をまとめて流して数字を出す。layouts の各置き方を試し、同じ札の組は最初に段1へ届いた置き方で打ち切る。
    戻り: {n, loops, passed, rows: [{id, cards, layout, stage, origin, passed, error?}]}。kw は run_candidate へ。"""
    out = []
    seen = set()
    for r in rows:
        ids = tuple(sorted(cards_of(r)))
        if ids in seen:
            continue
        seen.add(ids)
        rec = {"cards": list(ids), "stage": "none", "layout": None}
        for name in layouts:
            try:
                cand = candidate_of(rules, r, bases=bases, layout=name)
                try:
                    rep = run_candidate(rules, cand, **kw)
                    rec["shrunk"] = True
                except AssertionError:   # 縮約が元の盤面で再現できない: 縮約なしで証明書までは作る
                    rep = run_candidate(rules, cand, **{**kw, "shrink": False})
                    rec["shrunk"] = False
            except Exception as ex:   # noqa: BLE001  1件の失敗で全体を止めない
                rec.update(error=f"{type(ex).__name__}: {ex}"[:200], layout=name)
                continue
            s1, s2 = stage_of(rep)
            rec.update(id=cand["id"], layout=name, stage=rep["stage"], origin=rep["origin"], loop=s1, passed=s2,
                       failed_at=(rep['evidence'].failed_at() if rep.get('evidence') is not None else None))
            rec.pop("error", None)
            if s1:
                break
        out.append(rec)
        if log:
            log(rec)
    return {"n": len(out), "loops": sum(1 for x in out if x.get("loop")), "passed": sum(1 for x in out if x.get("passed")),
            "errors": sum(1 for x in out if x.get("error")), "rows": out}
