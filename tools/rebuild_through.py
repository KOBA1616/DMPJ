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
from dmsim.discovery.rebuild_supply import rebuild
from dmsim.eval import loop_entry as L
from dmsim.eval import reach_bound as RB
from dmsim.eval.api import measure_kill
from dmsim.eval.results import wilson


def through(rules, deck, entries, seeds, *, width, info, certs, workers, finish, save, fair_opts=None):
    r = measure_kill(rules, deck, entries, seeds, info=info, opp_level=1, max_own_turn=4, width=width, finish=finish, certs=certs, workers=workers, save=save,
                     fair_opts=fair_opts)
    s = r["summary"]
    bf = s.get("by_finish") or {}
    k = bf[s["best_finish"]]["kill"] if bf else s["kill"]
    p, lo, hi = wilson(k, s["n"])
    return {"n": s["n"], "reach": s["reach"], "kill": k, "kill_rate": round(p, 4), "kill_ci": [round(lo, 4), round(hi, 4)], "best_finish": s.get("best_finish")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", required=True); ap.add_argument("--entries", required=True); ap.add_argument("--tag", required=True)
    ap.add_argument("--finish", default="script,direct")
    ap.add_argument("--screen-n", type=int, default=32); ap.add_argument("--screen-width", type=int, default=100)
    ap.add_argument("--confirm-n", type=int, default=100); ap.add_argument("--confirm-width", type=int, default=300)
    ap.add_argument("--top", type=int, default=2); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--no-fair", action="store_true")
    a = ap.parse_args()
    rules = full_rules()
    entries = a.entries.split(",")
    finish = a.finish.split(",")
    certs = {k: v for k, v in auto_entries().items() if v}
    ls = L.load(entries[0])
    base = load_deck(str(ROOT / "data/decks" / f"{a.deck}.yaml"))
    variants = {"base": base}
    for kind in ("mill", "draw", "ramp", "cheat"):
        for ns in (4, 8):
            variants[f"{kind}{ns}"] = rebuild(rules, base, ls, kind, n_swap=ns)
    variants = {k: v for k, v in variants.items() if k == "base" or v != base}
    scored = []
    for name, deck in variants.items():   # 絞り込みの局は確認の局(100〜)と重ならない 300〜
        s = through(rules, deck, entries, range(300, 300 + a.screen_n), width=a.screen_width, info="cheat", certs=certs, workers=a.workers, finish=finish, save=f"rt-{a.tag}-screen-{name}")
        scored.append((s["kill"], s["reach"], name))
        print("screen", name, s, flush=True)
    scored.sort(reverse=True)
    names = ["base"] + [n for _, _, n in scored if n != "base"][:a.top]
    out = {"screen": scored, "confirm": {}}
    for name in names:
        deck = variants[name]
        row = {"cheat": through(rules, deck, entries, range(100, 100 + a.confirm_n), width=a.confirm_width, info="cheat", certs=certs, workers=a.workers, finish=finish, save=f"rt-{a.tag}-cheat-{name}")}
        if not a.no_fair:
            row["fair"] = through(rules, deck, entries, range(100, 100 + a.confirm_n), width=300, info="fair", certs=certs, workers=a.workers,
                                  finish=["script", "fair"], save=f"rt-{a.tag}-fair-{name}")
        rows = RB.reach_bound(rules, entries[0], range(1, 61), width=60, deck=deck)   # 既存の指標: 縮約 M への4T以内到達率(reach_bound)
        row["reach_bound_within4"] = round(RB.summarize(rows)["within4"], 4)
        out["confirm"][name] = row
        print("confirm", name, row, flush=True)
    b = out["confirm"]["base"]["cheat"]
    for name in names[1:]:
        c = out["confirm"][name]["cheat"]
        if c["kill_rate"] > b["kill_rate"] and c["kill_ci"][0] >= b["kill_rate"]:
            Path(ROOT / "data/decks/auto").mkdir(parents=True, exist_ok=True)
            path = ROOT / f"data/decks/auto/{a.tag}_{name}.yaml"
            path.write_text(yaml.safe_dump({"name": f"{a.tag}_{name}", "note": f"rebuild_through の案。元 {a.deck}。通し4Tキル(山札可視) {b['kill_rate']} → {c['kill_rate']}", "deck": variants[name]}, allow_unicode=True, sort_keys=False), encoding="utf-8")
            print("saved", path, flush=True)
    (ROOT / "logs").mkdir(exist_ok=True)
    (ROOT / "logs" / f"rebuild_through_{a.tag}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))


main()
