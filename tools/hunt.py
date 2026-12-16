"""部品探索を端から端まで回す（本体は dmsim/discovery/hunt_pipeline.py）。途中で止まっても同じ --out で再開する。
  python tools/hunt.py --out runs/hunt-YYYYMMDD [--workers 4] [--cheap] [--fresh] [--stages check,trial] [--no-register]
    [--trial-order embed --trial-top 500]   # 埋め込みの順位づけで試し打ちを並べて上限で切る
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.discovery import hunt_pipeline as H  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int)
    ap.add_argument("--cheap", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--stages")
    ap.add_argument("--top", type=int, default=0)
    ap.add_argument("--opp-level", type=int, default=1)
    ap.add_argument("--no-register", action="store_true")
    ap.add_argument("--fast-heavy", action="store_true", help="早く出せる重い札（G・ゼロ、踏み倒し等）を含む三角も集める")
    ap.add_argument("--since", help="前回の出力フォルダ。札データが変わった札を含む組だけ試す（差分）")
    ap.add_argument("--trial-order", default="as_is", choices=["as_is", "embed"],
                    help="試し打ちの順。embed = カードの埋め込み＋過去の試し打ちの合否で学習した順位づけ（dmsim/discovery/embed_rank.py）")
    ap.add_argument("--trial-top", type=int, default=0, help="試し打ちにかける上限（0 = 全部）")
    ap.add_argument("--no-labels", action="store_true", help="試し打ちの結果を順位づけの学習データ（data/discovery/trial_labels.jsonl）へ追記しない")
    a = ap.parse_args()
    cfg = H.Config(cheap=a.cheap, workers=a.workers, top=a.top, opp_level=a.opp_level, register=not a.no_register,
                     fast_heavy=a.fast_heavy, since=a.since,
                     trial_order=a.trial_order, trial_top=a.trial_top, labels=None if a.no_labels else H.Config.labels)
    if a.stages:
        cfg.stages = tuple(a.stages.split(","))
    r = H.run(load_rules(), a.out, cfg, fresh=a.fresh)
    print(r)
    sys.exit(2 if r.get("stopped") else 0)


if __name__ == "__main__":
    main()
