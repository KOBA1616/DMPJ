"""measure_kill の結果(JSONL)から「M に着いたのに勝てなかった局」を、終局の様子(final)で分類する（汎用診断）。

  python tools/diag_nowin.py data/results/<結果>.jsonl [--script-len N]
区分: no_reach / won / opp_won / script_stalled_early(<35%) / script_partial(35-90%) / script_nearly_done / その他の cause(win_step・need_card…)。
結果は data/results/diag_nowin-<元の名前>.jsonl に保存し、件数と M 到達ターン別の内訳を表示する。"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path


def classify(row: dict, script_len: int | None) -> str:
    c = row.get("cause")
    if c == "no_win":   # 直接探索（finish=direct）で勝てなかった局
        fi = row.get("final") or {}
        if fi.get("winner") == 1:
            return "direct_opp_won"
        if fi.get("turns_left_at_m") is not None and fi["turns_left_at_m"] <= 0:
            return "direct_no_time(M到達が4ターン目)"
        return "direct_shields_left" if fi.get("opp_shields", 0) > 0 else "direct_other"
    if c != "opp":
        return c or "other"
    fi = row.get("final") or {}
    left = (fi.get("script_left") or [None])[0]
    if fi.get("winner") == 1:
        return "opp_won"
    if left is None or not script_len:
        return "opp_no_detail"
    prog = (script_len - left) / script_len
    return "script_stalled_early(<35%)" if prog < 0.35 else "script_partial(35-90%)" if prog < 0.9 else "script_nearly_done"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--script-len", type=int, default=None, help="台本の手数（進捗の分母。無ければ opp は opp_no_detail）")
    a = ap.parse_args(argv)
    p = Path(a.path)
    rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()]
    rows = [r for r in rows if "seed" in r]
    out = [{"seed": r["seed"], "class": classify(r, a.script_len), "m_turn": r.get("m_turn"), "cause": r.get("cause")} for r in rows]
    dst = p.parent / f"diag_nowin-{p.stem}.jsonl"
    with dst.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps({"type": "diag", "source": p.name, "script_len": a.script_len}, ensure_ascii=False) + "\n")
        for o in out:
            fh.write(json.dumps(o, ensure_ascii=False) + "\n")
    print(dict(Counter(o["class"] for o in out)))
    print("M到達ターン:", dict(Counter(o["m_turn"] for o in out if o["m_turn"])))
    print("保存:", dst)


if __name__ == "__main__":
    main()
