"""逆算の計画(backplan)から作った経路で、M(入口)への到達率・到達ターンを成績表の物差し(measure_deck)で測る。
  python tools/measure_plan.py --entry jashin_abyss --deck path/to/deck.yaml --games 24 [--mult 5] [--out x.json]
腕: base(経路なし) と plan(計画から作った経路を葉の評価の点に足す)。相手は成績表の既定(トリガーデッキ)。"""
import argparse, json, sys, tempfile
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dmsim import load_rules  # noqa: E402
from dmsim.discovery import backplan as B  # noqa: E402
from dmsim.eval import loop_entry as L  # noqa: E402
from dmsim.eval import scorecard as SC  # noqa: E402
from dmsim.search.api import route_goal as RG  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--entry", required=True); ap.add_argument("--deck", required=True)
    ap.add_argument("--games", type=int, default=24); ap.add_argument("--mult", type=float, default=5.0)
    ap.add_argument("--arm", default="base,plan"); ap.add_argument("--budget", type=int, default=200)
    ap.add_argument("--max-turn", type=int, default=4); ap.add_argument("--out")
    a = ap.parse_args(argv)
    rules = load_rules()
    deck = yaml.safe_load(open(a.deck, encoding="utf-8"))["deck"]
    ls = L.load(a.entry)
    plan = B.plan(rules, B.Goal.from_minimal(json.loads((ROOT / "data/loops/entry" / f"{a.entry}.json").read_text(encoding="utf-8"))["minimal"], a.entry), deck)
    route = plan.to_route(a.entry, f"{a.entry}_plan_{Path(a.deck).stem}")
    rp = RG.ROUTE_DIR / f"{route['name']}.yaml"
    rp.write_text("# measure_plan.py が backplan から生成\n" + yaml.safe_dump(route, allow_unicode=True, sort_keys=False), encoding="utf-8")
    out = {"deck": a.deck, "plan_turn": plan.turn, "notes": plan.notes}
    from dmsim.search.api import turn as T
    for arm in a.arm.split(","):
        kw = {"route": route["name"], "route_opts": {"mult": a.mult, "partial": True}} if arm in ("plan", "first") else {}
        T.ROUTE_WANT = T.KEEP_HAND = None
        if arm == "first":   # 計画の手順を優先: 計画が唱える札をメインの先頭に、計画に要る札をマナに置かない
            T.ROUTE_WANT, T.KEEP_HAND = B.plan_hooks(plan)
        try:
            out[arm] = SC.measure_deck(rules, a.entry, deck, range(a.games), label=arm, max_turn=a.max_turn, budget=a.budget, **kw)
        finally:
            T.ROUTE_WANT = T.KEEP_HAND = None
    print(json.dumps({k: (v if k in ("deck", "plan_turn") else {m: v.get(m) for m in ("games", "cards", "entry_reach", "stage2", "kill_3_4")}) for k, v in out.items() if k != "notes"}, ensure_ascii=False))
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
