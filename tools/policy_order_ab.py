"""学習方策で探索の候補手を並べ替える効果を、測定対象3デッキの通し4Tキル率で A/B 比較する（案C）。
  python tools/run_quiet.py -- python tools/policy_order_ab.py --model path/to/model.npz --games 48 --workers 4 --info fair,cheat
同じ局（シード）を off（従来）と policy（方策の並べ替え）で測り、局ごとの勝ちの差（両方勝ち/片方だけ/両方負け）を出す。
デッキと入口は configs/target_decks.yaml の3デッキ（saga_user_v1 / jashin_abyss_user1 / jashin_abyss_user2）。
効くのは TurnSearch を使う段（勝ち切り・公平探索の各ターン）と M 到達のビーム（reach_target。並べ替え＋ --beam-prior で順位の罰則）。
結果は data/results/policy_ab-<arm>-<info>-<deck>-*.jsonl と、要約を data/results/policy_ab_summary-<tag>.json に保存する。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dmsim.cards.decks import load_deck  # noqa: E402
from dmsim.discovery.killrate import auto_entries  # noqa: E402
from dmsim.eval.api import measure_kill  # noqa: E402

ENTRIES = {"saga_user_v1": "saga", "jashin_abyss_user1": "auto/jashin_part_a_w1", "jashin_abyss_user2": "auto/jashin_part_a_w1"}


def paired(off_rows, pol_rows) -> dict:
    """同じシードの行を突き合わせ、勝ち（win_turn あり）の組を数える。"""
    a = {r["seed"]: r.get("win_turn") is not None for r in off_rows}
    b = {r["seed"]: r.get("win_turn") is not None for r in pol_rows}
    s = sorted(set(a) & set(b))
    return {"n": len(s), "off_win": sum(a[x] for x in s), "policy_win": sum(b[x] for x in s),
            "both": sum(a[x] and b[x] for x in s), "only_off": sum(a[x] and not b[x] for x in s),
            "only_policy": sum(b[x] and not a[x] for x in s)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--games", type=int, default=48)
    ap.add_argument("--first-seed", type=int, default=100)
    ap.add_argument("--info", default="fair,cheat")
    ap.add_argument("--decks", default=None, help="既定は configs/target_decks.yaml の全デッキ")
    ap.add_argument("--width", type=int, default=300)
    ap.add_argument("--budget", type=int, default=6000)
    ap.add_argument("--cap", type=int, default=None, help="上位 cap 個に枝刈り（既定なし=並べ替えだけ）")
    ap.add_argument("--beam-prior", type=float, default=0.0, help="M 到達ビームの点数から 値×方策順位 を引く（0 は並べ替えだけ）")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--tag", default="v1")
    a = ap.parse_args(argv)
    from dmsim.ai.policy_order import install_policy_order, load_policy_model, uninstall_policy_order
    import os
    from dmsim.base.workspace import load_rules
    os.environ.pop("DMSIM_SKIP_CONVERTED", None)   # converted.yaml 込み（tests/_conv_cache.full_rules と同じ。Kaggle には tests が無い）
    rules = load_rules()
    model, vocab = load_policy_model(a.model, rules)
    targets = {d["name"]: d["path"] for d in yaml.safe_load((ROOT / "configs/target_decks.yaml").read_text(encoding="utf-8"))["decks"]}
    names = a.decks.split(",") if a.decks else list(targets)
    certs = {k: v for k, v in auto_entries().items() if v}
    seeds = range(a.first_seed, a.first_seed + a.games)
    out = {"model": Path(a.model).name, "games": a.games, "first_seed": a.first_seed, "cap": a.cap, "beam_prior": a.beam_prior, "results": []}
    for info in a.info.split(","):
        for name in names:
            deck = load_deck(str(ROOT / targets[name]))
            rows = {}
            for arm in ("off", "policy"):
                if arm == "policy":
                    install_policy_order(model, vocab, cap=a.cap, beam_prior=a.beam_prior)
                try:
                    r = measure_kill(rules, deck, [ENTRIES[name]], seeds, info=info, width=a.width, budget=a.budget,
                                     certs=certs, workers=a.workers, save=f"policy_ab-{arm}-{info}-{name}")
                finally:
                    uninstall_policy_order()
                rows[arm] = r["rows"]
            res = {"deck": name, "info": info, **paired(rows["off"], rows["policy"])}
            out["results"].append(res)
            print(json.dumps(res, ensure_ascii=False), flush=True)
    p = ROOT / "data/results" / f"policy_ab_summary-{a.tag}.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
