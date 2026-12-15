"""組み直し案の自動探索を、開幕からの通し4Tキル率(eval.api.measure_kill)で評価する（デッキ・入口を問わない）。
1) 絞り込み: rebuild_supply の案(供給札の種類×置換枚数、律速でない中核を外す案)を、狭い幅・少ない局の通しで測り順位づけ。
2) 確認: 元デッキと上位案を同じ局(100局・山札可視・幅300)で測り直し、公平水準も併記。既存の指標(reach_bound の4T以内到達率)も並べて残す。
   元より通しキル率が上がり、案の95%区間の下端が元の値以上なら、案を data/decks/auto/<tag>_<案>.yaml に保存する（元デッキは書き換えない）。
  python tools/run_quiet.py -- python tools/rebuild_through.py --deck basebuild_saga_v3 --entries saga --tag saga
結果は data/results/*.jsonl と logs/rebuild_through_<tag>.json。"""
import argparse, json, sys
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tests"))
from _conv_cache import full_rules
from dmsim.cards.decks import load_deck
from dmsim.discovery.killrate import auto_entries
from dmsim.discovery.rebuild_through import RebuildSpec, rebuild_through


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", required=True); ap.add_argument("--entries", required=True); ap.add_argument("--tag", required=True)
    ap.add_argument("--finish", default="script,direct")
    ap.add_argument("--screen-n", type=int, default=32); ap.add_argument("--screen-width", type=int, default=100)
    ap.add_argument("--confirm-n", type=int, default=100); ap.add_argument("--confirm-width", type=int, default=300)
    ap.add_argument("--top", type=int, default=2); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--no-fair", action="store_true")
    ap.add_argument("--kinds", default="mill,draw,ramp,cheat"); ap.add_argument("--swaps", default="4,8")
    a = ap.parse_args()
    spec = RebuildSpec(finish=tuple(a.finish.split(",")), screen_n=a.screen_n, screen_width=a.screen_width, confirm_n=a.confirm_n,
                       confirm_width=a.confirm_width, top=a.top, with_fair=not a.no_fair, workers=a.workers, tag=a.tag,
                       kinds=tuple(a.kinds.split(",")), swaps=tuple(int(x) for x in a.swaps.split(",")))
    rules = full_rules()
    certs = {k: v for k, v in auto_entries().items() if v}
    base = load_deck(str(ROOT / "data/decks" / f"{a.deck}.yaml"))
    rep = rebuild_through(rules, base, a.entries.split(","), certs=certs, spec=spec, log=lambda m: print(m, flush=True))
    if rep.best:
        b = rep.confirm["base"]["cheat"]; c = rep.confirm[rep.best]["cheat"]
        (ROOT / "data/decks/auto").mkdir(parents=True, exist_ok=True)
        path = ROOT / f"data/decks/auto/{a.tag}_{rep.best}.yaml"
        path.write_text(yaml.safe_dump({"name": f"{a.tag}_{rep.best}", "note": f"rebuild_through の案。元 {a.deck}。通し4Tキル(山札可視) {b.kill_rate} → {c.kill_rate}", "deck": rep.decks[rep.best]}, allow_unicode=True, sort_keys=False), encoding="utf-8")
        print("saved", path, flush=True)
    (ROOT / "logs").mkdir(exist_ok=True)
    (ROOT / "logs" / f"rebuild_through_{a.tag}.json").write_text(json.dumps(rep.as_dict(), ensure_ascii=False, indent=1))


main()
