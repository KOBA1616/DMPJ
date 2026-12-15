"""登録簿の各入口から候補デッキを自動で組み、開幕からの通し4Tキル率(eval.api.measure_kill)で入れ替え探索して、表とデッキを残す（目的③）。
1) 組み立て: autodeck.design_decks(供給札の配分違い) 2) 絞り込み: 狭い幅・少ない局の通し 3) 入れ替え探索: 穴埋め/供給札1種(最大4枚)を供給候補に替える山登り
4) 確認: 上位を広い幅・多い局で測り直し(山札可視。--fair で公平水準も)。評価は到達も併記。指定3デッキと既存デッキは書き換えず、派生は data/decks/auto/through_*.yaml。
  python tools/run_quiet.py -- python tools/auto_deck_through.py [--entries auto/jashin_part_a_w1 ...] [--workers 4]
結果: logs/auto_deck_through.json と docs/auto-deck-through-<日付>.md（--table で出力先）。測定の局は 絞り込み・探索 300〜、確認 100〜、台本基準局 1〜5 と重ならない。"""
import argparse, datetime, json, random, sys
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tests"))
from dmsim.base.workspace import load_rules
from dmsim.discovery import autodeck as AD
from dmsim.discovery import basebuild as B
from dmsim.discovery.killrate import auto_entries
from dmsim.discovery.rebuild_supply import supply_candidates
from dmsim.eval import loop_entry as L
from dmsim.eval.api import measure_kill
from dmsim.eval.results import wilson

FORBIDDEN = ("psychic", "gr", "サイキック")   # 形式外(サイキック・GR)は使わない


_CACHE_PATH = ROOT / "logs/auto_deck_through_cache.json"
_CACHE: dict = json.loads(_CACHE_PATH.read_text()) if _CACHE_PATH.exists() else {}
_DEADLINE = [None]


def through(rules, deck, entries, seeds, *, width, info, certs, workers, finish, save=None, target="m"):
    """通しキル率。同じ条件の結果は logs/auto_deck_through_cache.json に残し、再実行で続きから(時間切れは _DEADLINE で SystemExit)。
    target='win' は M を経由せず勝ちを直接目標(山札可視のみ。attack 型を含む直接探索)。"""
    import hashlib, time
    seeds = list(seeds)
    key = hashlib.md5(json.dumps([sorted(deck), list(entries), seeds[0], len(seeds), width, info, finish, target]).encode()).hexdigest()
    if key in _CACHE:
        return _CACHE[key]
    if _DEADLINE[0] and time.time() > _DEADLINE[0]:
        print("時間切れ: 続きは同じコマンドで再実行", flush=True); raise SystemExit(75)
    r = measure_kill(rules, deck, entries, seeds, info=info, opp_level=1, max_own_turn=4, width=width, finish=finish, certs=certs, workers=workers, save=save, target=target)
    s = r["summary"]
    bf = s.get("by_finish") or {}
    k = bf[s["best_finish"]]["kill"] if bf else s["kill"]
    p, lo, hi = wilson(k, s["n"])
    out = {"n": s["n"], "reach": s["reach"], "kill": k, "kill_rate": round(p, 4), "kill_ci": [round(lo, 4), round(hi, 4)], "target": target}
    _CACHE[key] = out
    _CACHE_PATH.parent.mkdir(exist_ok=True); _CACHE_PATH.write_text(json.dumps(_CACHE))
    return out


def best_through(rules, deck, entry, seeds, **kw):
    """M 経由と直接探索(target=win)の両方で測り、良いほうを採る(M 経由だけだと上限が下がる、#850)。"""
    m = through(rules, deck, [entry], seeds, target="m", **kw)
    w = through(rules, deck, [entry], seeds, target="win", **{**kw, "finish": ["direct"], "info": "cheat"}) if kw["info"] == "cheat" else None
    b = max([x for x in (m, w) if x], key=lambda x: (x["kill"], x["reach"]))
    return {**b, "m": m, "win": w}


def legal(rules, deck):
    """40枚・各4枚以内・形式外(サイキック・GR等)なし。"""
    from collections import Counter
    if len(deck) != 40 or max(Counter(deck).values()) > 4:
        return False
    for c in set(deck):
        d = rules.cards[c]
        t = " ".join(str(x).lower() for x in (getattr(d, "types", None) or [getattr(d, "type", "")]))
        if any(w in t for w in FORBIDDEN) or c.startswith("T"):
            return False
    return True


def neighbors(rules, deck, ls, raw, rng, n):
    """入れ替え案: 中核(入口Mが名前で指定する札)以外の1種を、供給候補(ramp/cheat/draw/mill)1種に同枚数で替える。"""
    keep = {p.match.get("name") for p in ls.minimal if p.match.get("name")}
    names = lambda c: rules.cards[c].name
    out = []
    movable = sorted({c for c in deck if names(c) not in keep})
    pool = []
    for k in AD.KINDS:
        pool += [c for _, _, c in supply_candidates(rules, deck, ls, k)[:12] if AD._usable(rules, raw, c)]
    pool = [c for c in dict.fromkeys(pool) if c not in deck]
    for _ in range(n * 4):
        if not movable or not pool: break
        a, b = rng.choice(movable), rng.choice(pool)
        new = [b if c == a else c for c in deck]
        if legal(rules, new) and new not in out:
            out.append(new)
        if len(out) >= n: break
    return out


def score(r):
    return (r["kill"], r["reach"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entries", nargs="*"); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--screen-n", type=int, default=24); ap.add_argument("--screen-width", type=int, default=60)
    ap.add_argument("--steps", type=int, default=3); ap.add_argument("--per-step", type=int, default=4)
    ap.add_argument("--confirm-n", type=int, default=100); ap.add_argument("--confirm-width", type=int, default=300)
    ap.add_argument("--top", type=int, default=1); ap.add_argument("--fair", action="store_true")
    ap.add_argument("--finish", default="direct"); ap.add_argument("--table")
    ap.add_argument("--seed", type=int, default=0); ap.add_argument("--max-seconds", type=int, default=540)
    a = ap.parse_args()
    import time; _DEADLINE[0] = time.time() + a.max_seconds
    rules = load_rules(); raw = B._raw_cards(rules)
    certs = {k: v for k, v in auto_entries().items() if v}
    finish = a.finish.split(",")
    rng = random.Random(a.seed)
    sseeds = range(300, 300 + a.screen_n)
    names = a.entries or [k for k in auto_entries()]
    rows = []
    done = ROOT / 'logs/auto_deck_through_rows.json'
    rows = json.loads(done.read_text()) if done.exists() else []
    for entry in names:
        if any(r['entry'] == entry for r in rows): continue
        try:
            ls = L.load(entry); designs = AD.design_decks(rules, ls, raw=raw)
        except Exception as ex:
            print("skip", entry, repr(ex)[:100], flush=True); continue
        designs = {k: v for k, v in designs.items() if legal(rules, v)}
        if not designs:
            print("skip(no design)", entry, flush=True); continue
        scored = []
        for nm, d in designs.items():
            s = best_through(rules, d, entry, sseeds, width=a.screen_width, info="cheat", certs=certs, workers=a.workers, finish=finish)
            scored.append((score(s), nm, d, s)); print("screen", entry, nm, s, flush=True)
        scored.sort(key=lambda t: t[0], reverse=True)
        for _, nm, d, s0 in scored[:a.top]:
            cur, cs, trail = d, s0, [nm]
            for step in range(a.steps):   # 山登り: 良くなった案を採る(キル→到達の順)
                best = None
                for nd in neighbors(rules, cur, ls, raw, rng, a.per_step):
                    s = best_through(rules, nd, entry, sseeds, width=a.screen_width, info="cheat", certs=certs, workers=a.workers, finish=finish)
                    if score(s) > score(cs) and (best is None or score(s) > score(best[1])): best = (nd, s)
                if not best: break
                cur, cs = best; trail.append(f"swap{step + 1}"); print("climb", entry, trail[-1], cs, flush=True)
            row = {"entry": entry, "design": nm, "trail": trail, "deck": cur, "screen": cs}
            row["cheat"] = best_through(rules, cur, entry, range(100, 100 + a.confirm_n), width=a.confirm_width, info="cheat", certs=certs, workers=a.workers, finish=finish)
            if a.fair:
                row["fair"] = through(rules, cur, [entry], range(100, 100 + a.confirm_n), width=a.confirm_width, info="fair", certs=certs, workers=a.workers, finish=["fair"])
            print("confirm", entry, nm, row["cheat"], row.get("fair"), flush=True)
            rows.append(row); done.write_text(json.dumps(rows, ensure_ascii=False))
            tag = entry.replace("/", "_")
            out = ROOT / "data/decks/auto"; out.mkdir(parents=True, exist_ok=True)
            (out / f"through_{tag}_{nm}.yaml").write_text(yaml.safe_dump({"name": f"through_{tag}_{nm}", "note": f"auto_deck_through の案。入口 {entry}、{'→'.join(trail)}。通し4Tキル(山札可視) {row['cheat']['kill_rate']}",
                                                                           "entry": entry, "deck": cur}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    rows.sort(key=lambda r: (r["cheat"]["kill_rate"], r["cheat"]["reach"]), reverse=True)
    (ROOT / "logs").mkdir(exist_ok=True)
    (ROOT / "logs/auto_deck_through.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    t = ["| 入口 | 案 | 経路 | 到達/n | 通し4Tキル(山札可視) 95%区間 | 公平 |", "|---|---|---|---|---|---|"]
    for r in rows:
        c = r["cheat"]; f = r.get("fair")
        t.append(f"| {r['entry']} | {r['design']} | {'→'.join(r['trail'])} | {c['reach']}/{c['n']} | {c['kill']}/{c['n']} = {c['kill_rate']:.1%} {c['kill_ci']} | {(str(f['kill']) + '/' + str(f['n'])) if f else '-'} |")
    p = Path(a.table or ROOT / f"docs/auto-deck-through-{datetime.date.today():%Y%m%d}.md")
    p.write_text("# 登録簿の入口から自動生成したデッキの通し4Tキル率\n\n相手はトリガーデッキ(段階1)、自分の4T以内、局=100〜(確認)。デッキは data/decks/auto/through_*.yaml。\n\n" + "\n".join(t) + "\n", encoding="utf-8")
    print("\n".join(t))


if __name__ == "__main__":
    main()
