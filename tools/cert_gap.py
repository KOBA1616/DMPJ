"""証明書のない入口の一覧と、自動の証明書づくり。
  python tools/cert_gap.py              # 一覧（登録簿の全行の証明書の有無）
  python tools/cert_gap.py --fill [--seconds 540] [--item-seconds 240] [--only id ...] [--retry] [--long --seconds 7200 --item-seconds 7200]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dmsim.discovery import certgap as G  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--fill", action="store_true")
ap.add_argument("--seconds", type=float, default=540)
ap.add_argument("--item-seconds", type=float, default=240)
ap.add_argument("--only", nargs="*")
ap.add_argument("--retry", action="store_true")
ap.add_argument("--long", action="store_true", help="短い枠で timeout した入口だけを長い枠で試す（--seconds / --item-seconds を長くして使う）")
a = ap.parse_args()
for r in G.audit():
    print(f"{r['status']:12} {r['kind']:8} {r['id']:28} moves={r['n_moves']} {r['failed_at'] or ''}")
if a.fill:
    for k, v in G.fill(seconds=a.seconds, item_seconds=a.item_seconds, only=a.only, retry=a.retry, long=a.long).items():
        print("state", k, v)
