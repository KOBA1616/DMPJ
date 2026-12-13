"""登録簿の組ごとに「どこが詰まりか」を同じ物差しで測る（2026-12-13、notes/combo-bottleneck-others-20261213.md）。
キル率 ≒ M到達率 × Mからの勝ち切り率 の3つの数を、組ごと・測り方ごとに1行の JSON で出す（既存の窓口を呼ぶだけ）。
  reach  : M到達率（通常開幕・公平探索、トリガーデッキ相手、4ターン以内）… scorecard.measure_deck
  bound  : 理想の手での到達上限（山札の順を見てよい試験モード、自分の6ターンまで）… reach_bound
  finish : Mからの勝ち切り率（証明書と記録した勝ち手順を山札を見ずに実行、トリガーデッキ相手）… executor.measure_procedure
使い方: python tools/measure_other_combos.py <id> <reach|bound|finish> --seeds 24 [--out 結果.jsonl]
登録済み(entries)に無ければ棄却側(rejected)の行を使う（lw-* は段1・段2の検証で棄却された行に入口と経路がある）。"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def find_row(reg: dict, cid: str) -> tuple[dict | None, str | None]:
    for kind in ("entries", "rejected"):
        row = next((r for r in reg[kind] if r.get("id") == cid), None)
        if row:
            return row, kind
    return None, None


def measure(cid: str, part: str, n: int, *, width: int = 300) -> dict:
    from dmsim.base import registry as R
    from dmsim.base.workspace import load_rules
    from dmsim.eval import executor as X
    from dmsim.eval import loop_entry as L
    from dmsim.eval import reach_bound as RB
    from dmsim.eval import scorecard as SC
    reg = R.load()
    row, kind = find_row(reg, cid)
    out = {"id": cid, "part": part, "seeds": n, "registry": kind}
    if row is None:
        return {**out, "error": "登録簿に無い"}
    name = R.entry_name(row)
    if name is None:
        return {**out, "error": "入口局面が無い（手順だけの型）"}
    if not (L.ROOT / f"{name}.json").exists():
        return {**out, "error": f"入口ファイルが無い: {name}"}
    rules = load_rules()
    ls = L.load(name)
    deck = L.deck_of(ls)
    seeds = range(1, n + 1)
    t0 = time.time()
    if part == "reach":
        route = row.get("route_stages") if isinstance(row.get("route_stages"), str) else None
        r = SC.measure_deck(rules, name, deck, seeds, label=cid, route=route, allow_small=True, max_turn=4)
        r.pop("reach_rows", None)
        out.update(entry_reach=r["entry_reach"], cards=r["cards"], stage2=r["stage2"], kill_3_4=r["kill_3_4"], via=r["via"], route=r["route"])
    elif part == "bound":
        rows = RB.reach_bound(rules, name, seeds, width=width, max_own_turn=RB.DECISION_OWN_TURN)
        out.update(RB.summarize(rows), width=width)
    elif part == "finish":
        cr = R.cert_row(cid, reg)
        cert = (cr or {}).get("certificate")
        out["certificate"] = "登録簿" if cert and cert.get("moves") else "なし（その場で find_certificate）"
        p = X.measure_procedure(rules, cid, seeds, cert=cert if cert and cert.get("moves") else None, entry_ls=ls, opp_level=1, max_turn=4)
        rows = p.pop("rows", [])
        out.update({k: p.get(k) for k in ("error", "rate", "rate_exact", "rate_with_fallback", "win_turns", "causes", "ref_seeds", "scripts", "laps")})
        nn = len(rows) or 1
        out["finish_within"] = round(sum(1 for r in rows if r.get("procedural") and r.get("win_turn") is not None and r["win_turn"] <= 4) / nn, 4)
    else:
        raise ValueError(part)
    out["sec"] = round(time.time() - t0, 1)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("id")
    ap.add_argument("part", choices=["reach", "bound", "finish"])
    ap.add_argument("--seeds", type=int, default=24)
    ap.add_argument("--width", type=int, default=300)
    ap.add_argument("--out", default=None, help="結果を1行追記する JSONL")
    a = ap.parse_args(argv)
    try:
        res = measure(a.id, a.part, a.seeds, width=a.width)
    except Exception as e:   # 測れなかった組も理由つきで1行残す
        res = {"id": a.id, "part": a.part, "seeds": a.seeds, "error": f"{type(e).__name__}: {e}"[:300]}
    line = json.dumps(res, ensure_ascii=False, default=str)
    print(line)
    if a.out:
        with open(a.out, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
