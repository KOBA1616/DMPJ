"""発見の自動実行（1コマンド）。Claude の定期実行でも、Claude なし（cron 等）でも同じ。

  python tools/auto_hunt.py                       # configs/auto_hunt.yaml の設定で回す
  python tools/auto_hunt.py --seconds 600 --games 2
終了コード: 0=正常（登録・証明書があれば hunt_latest.json に出る）、1=1局以上でエラー。
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.discovery import autohunt as AH  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "configs" / "auto_hunt.yaml"))
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--games", type=int, help="1デッキあたりの対局数")
    ap.add_argument("--seed", type=int)
    a = ap.parse_args(argv)
    cfg = AH.load_config(a.config, seconds=a.seconds, games_per_deck=a.games, seed=a.seed)
    s = AH.run_hunt(load_rules(), cfg)
    print(json.dumps({k: s[k] for k in ("games", "errors", "stages", "registered", "certified", "regression_failed", "seconds")}, ensure_ascii=False))
    if s.get("killrate"):
        k = s["killrate"]
        print(json.dumps({"killrate": {x: k[x] for x in ("measured", "errors", "best", "meets_target", "target")}}, ensure_ascii=False))
    return 1 if s["errors"] or s["regression_failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
