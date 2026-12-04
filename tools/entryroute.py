"""入口の札を場へ出す経路を自動で探し、基盤を組んで測る（dmsim/discovery/entryroute.py）。
  python tools/entryroute.py routes jashin_abyss            # 経路の部品の一覧（札名は見ない）
  python tools/entryroute.py build jashin_abyss [--games 20] [--tag _routes]
標的は登録簿候補の core（part: loop）全部。入口局面は data/loops/entry/<名前>.json。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.base.registry import load_candidates  # noqa: E402
from dmsim.discovery import basebuild as B, entryroute as R  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["routes", "build"])
    ap.add_argument("name")
    ap.add_argument("--games", type=int, default=B.FAST_GAMES)
    ap.add_argument("--steps", type=int, default=3)
    ap.add_argument("--tag", default="_routes")
    ap.add_argument("--extra-civ", default=None, help="核の文明に足す1文明（例 fire）。手札から出す・コスト軽減の部品をその文明からも拾う")
    a = ap.parse_args(argv)
    rules = load_rules()
    cand = {c["id"]: c for c in load_candidates()}[a.name]
    core = {c["id"]: B.COPIES for c in cand["core"]}
    targets = list(core)
    if a.mode == "routes":
        found = R.find_routes(rules, targets, civs=B.core_civs(rules, core) | ({a.extra_civ} if a.extra_civ else set()))
        print(R.summarize(found))
        print(json.dumps(R.pick_candidates(found), ensure_ascii=False))
        return 0
    b = R.build_routes(rules, core, a.name, targets, seeds=range(1, a.games + 1), max_steps=a.steps, extra_civ=a.extra_civ, log=lambda s: print(s, flush=True))
    out = ROOT / "data/discovery/basebuild"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{a.name}{a.tag}.json").write_text(json.dumps({"combo": a.name, "core": core, "added": b.added, "score": b.score, **b.measured},
                                                         ensure_ascii=False, indent=1), encoding="utf-8")
    (ROOT / "data/decks" / f"basebuild_{a.name}{a.tag}.yaml").write_text(yaml.safe_dump(
        {"name": f"basebuild_{a.name}{a.tag}", "note": "tools/entryroute.py build（経路の部品を候補に貪欲）", "combos": [a.name], "deck": b.deck},
        allow_unicode=True, sort_keys=False), encoding="utf-8")
    print("採用", [x["name"] for x in b.added], "点", round(b.score, 2), b.measured["summary"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
