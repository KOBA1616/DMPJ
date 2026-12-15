"""登録簿の入口から候補デッキを自動で組み、通し4Tキル率で入れ替え探索して、表とデッキを残す（本体は dmsim/discovery/autodeck_through.py）。
  python tools/auto_deck_through.py [--entries auto/jashin_part_a_w1 auto/saga_user_v1_m,saga ...] [--base-deck data/decks/saga_user_v1.yaml] [--max-seconds 480]
入口は空白区切りで1組ずつ、同じ組で併用する入口はカンマでつなぐ（先頭の M で中核を決める）。--max-seconds で止まり、同じコマンドで続きから再開する（logs/auto_deck_through_*.json）。
既存デッキ・指定3デッキは書き換えず、派生は data/decks/auto/through_*.yaml、表は docs/auto-deck-through-<日付>.md（--table）。"""
import argparse, datetime, json, sys, time
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dmsim.base.workspace import load_rules
from dmsim.cards.decks import load_deck
from dmsim.discovery import autodeck_through as T
from dmsim.discovery.killrate import auto_entries


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entries", nargs="*"); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--screen-n", type=int, default=24); ap.add_argument("--screen-width", type=int, default=60)
    ap.add_argument("--steps", type=int, default=3); ap.add_argument("--per-step", type=int, default=4)
    ap.add_argument("--confirm-n", type=int, default=100); ap.add_argument("--confirm-width", type=int, default=300)
    ap.add_argument("--fair", action="store_true"); ap.add_argument("--objective", default="cheat", choices=["cheat", "fair", "mix"]); ap.add_argument("--fair-width", type=int, default=100); ap.add_argument("--finish", default="direct")
    ap.add_argument("--base-deck"); ap.add_argument("--table"); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--max-seconds", type=int, default=480); ap.add_argument("--state", default="auto_deck_through")
    a = ap.parse_args()
    rules = load_rules()
    certs = {k: v for k, v in auto_entries().items() if v}
    spec = T.DeckSpec(a.screen_n, a.screen_width, a.steps, a.per_step, a.confirm_n, a.confirm_width, 1, a.fair, tuple(a.finish.split(",")), a.workers, a.seed, a.objective, a.fair_width)
    cache = T.Cache(ROOT / f"logs/{a.state}_cache.json", time.time() + a.max_seconds)
    rows_p = ROOT / f"logs/{a.state}_rows.json"
    rows = json.loads(rows_p.read_text()) if rows_p.exists() else []
    base = load_deck(a.base_deck) if a.base_deck else None
    groups = [g.split(",") for g in (a.entries or list(auto_entries()))]
    for g in groups:
        if any(r["entries"] == g for r in rows):
            continue
        try:
            row = T.run_group(rules, g, spec, cache, certs=certs, base_deck=base)
        except T.TimeUp:
            print("時間切れ: 続きは同じコマンドで再実行", flush=True); sys.exit(75)
        except Exception as ex:
            print("skip", g, repr(ex)[:100], flush=True); continue
        if not row:
            continue
        tag = "_".join(x.replace("/", "_") for x in g)
        out = ROOT / "data/decks/auto"; out.mkdir(parents=True, exist_ok=True)
        (out / f"through_{tag}_{row['design']}.yaml").write_text(yaml.safe_dump({"name": f"through_{tag}_{row['design']}", "note": f"auto_deck_through の案。入口 {','.join(g)}、{'→'.join(row['trail'])}。通し4Tキル(山札可視) {row['cheat']['kill_rate']}",
                                                                                  "entry": ",".join(g), "deck": row["deck"]}, allow_unicode=True, sort_keys=False), encoding="utf-8")
        rows.append(row); rows_p.write_text(json.dumps(rows, ensure_ascii=False))
    rows.sort(key=lambda r: (r["cheat"]["kill_rate"], r["cheat"]["reach"]), reverse=True)
    t = ["| 入口 | 目的 | 案 | 経路 | 山札可視 | 公平 | 元デッキ 可視/公平 |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        c, b, f = r["cheat"], r.get("base_cheat"), r.get("fair")
        bf = r.get("base_fair")
        t.append(f"| {','.join(r['entries'])} | {r.get('objective', 'cheat')} | {r['design']} | {'→'.join(r['trail'])} | {c['kill']}/{c['n']} | {(str(f['kill']) + '/' + str(f['n'])) if f else '-'} | {(str(b['kill']) + '/' + str(b['n'])) if b else '-'} / {(str(bf['kill']) + '/' + str(bf['n'])) if bf else '-'} |")
    p = Path(a.table or ROOT / f"docs/auto-deck-through-{datetime.date.today():%Y%m%d}.md")
    p.write_text("# 登録簿の入口から自動生成したデッキの通し4Tキル率\n\n相手はトリガーデッキ(段階1)、自分の4T以内、確認は局100〜。M 経由と直接探索の良いほう。\n\n" + "\n".join(t) + "\n", encoding="utf-8")
    print("\n".join(t))


if __name__ == "__main__":
    main()
