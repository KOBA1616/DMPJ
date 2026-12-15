"""登録簿の入口（1つ、または併用する複数）から候補デッキを自動で組み、開幕からの通し4Tキル率(eval.api.measure_kill)で入れ替え探索する（目的③、発見→デッキ生成）。
  row = run_group(rules, ["auto/saga_user_v1_m", "saga"], DeckSpec(), clock_limit=deadline, cache=Cache(path), base_deck=元デッキ)
1) 組み立て: autodeck.design_decks(供給札の配分違い)＋元デッキ 2) 絞り込み: 狭い幅・少ない局 3) 入れ替え山登り: 中核以外の1種を供給候補に替える 4) 確認: 広い幅・多い局。
評価は M 経由と直接探索(target=win)の両方で測り良いほうを採る。同じ条件の結果は Cache に残り、時間切れ(TimeUp)の後に同じ呼び出しで続きから。
局は 絞り込み・探索 300〜、確認 100〜（台本の基準局 1〜5 と重ならない）。形式外(サイキック・GR)と各4枚超は除く。既存デッキは書き換えず、保存は呼び出し側（data/decks/auto/through_*）。"""
from __future__ import annotations

import hashlib
import json
import random
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from ..eval import loop_entry as L
from ..eval.api import measure_kill
from ..eval.results import wilson
from . import autodeck as AD
from . import basebuild as B
from .rebuild_supply import supply_candidates

FORBIDDEN = ("psychic", "gr", "サイキック")


class TimeUp(Exception):
    """時間切れ。キャッシュは保存済みなので、同じ呼び出しで続きから再開できる。"""


@dataclass(frozen=True)
class DeckSpec:
    screen_n: int = 24
    screen_width: int = 60
    steps: int = 3
    per_step: int = 4
    confirm_n: int = 100
    confirm_width: int = 300
    top: int = 1
    with_fair: bool = False
    finish: tuple[str, ...] = ("direct",)
    workers: int | None = 4
    seed: int = 0
    objective: str = "cheat"   # 山登りの目的: cheat(山札可視のみ) / fair(山札を見ない公平のみ) / mix(両方の平均)
    fair_width: int = 100


class Cache:
    def __init__(self, path=None, deadline: float | None = None):
        self.path = Path(path) if path else None
        self.d = json.loads(self.path.read_text()) if self.path and self.path.exists() else {}
        self.deadline = deadline

    def save(self):
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True); self.path.write_text(json.dumps(self.d))


def legal(rules, deck) -> bool:
    if len(deck) != 40 or max(Counter(deck).values()) > 4:
        return False
    for c in set(deck):
        d = rules.cards[c]
        t = " ".join(str(x).lower() for x in (getattr(d, "types", None) or [getattr(d, "type", "")]))
        if any(w in t for w in FORBIDDEN) or c.startswith("T"):
            return False
    return True


def through(rules, deck, entries, seeds, cache: Cache, *, width, info, certs, workers, finish, target="m") -> dict:
    seeds = list(seeds)
    key = hashlib.md5(json.dumps([sorted(deck), list(entries), seeds[0], len(seeds), width, info, list(finish), target]).encode()).hexdigest()
    if key in cache.d:
        return cache.d[key]
    if cache.deadline and time.time() > cache.deadline:
        raise TimeUp()
    r = measure_kill(rules, deck, entries, seeds, info=info, opp_level=1, max_own_turn=4, width=width, finish=list(finish), certs=certs, workers=workers, target=target)
    s = r["summary"]
    bf = s.get("by_finish") or {}
    k = bf[s["best_finish"]]["kill"] if bf else s["kill"]
    p, lo, hi = wilson(k, s["n"])
    out = {"n": s["n"], "reach": s["reach"], "kill": k, "kill_rate": round(p, 4), "kill_ci": [round(lo, 4), round(hi, 4)], "target": target}
    cache.d[key] = out; cache.save()
    return out


def best_through(rules, deck, entries, seeds, cache, **kw) -> dict:
    """M 経由と直接探索(target=win)の両方で測り、良いほうを採る（M 経由だけだと上限が下がる、#850）。"""
    m = through(rules, deck, entries, seeds, cache, target="m", **kw)
    w = through(rules, deck, [], seeds, cache, target="win", **{**kw, "finish": ("direct",), "info": "cheat"}) if kw["info"] == "cheat" else None
    b = max([x for x in (m, w) if x], key=lambda x: (x["kill"], x["reach"]))
    return {**b, "m": m, "win": w}


def neighbors(rules, deck, ls, raw, rng, n) -> list:
    keep = {p.match.get("name") for p in ls.minimal if p.match.get("name")}
    movable = sorted({c for c in deck if rules.cards[c].name not in keep})
    pool = []
    for k in AD.KINDS:
        pool += [c for _, _, c in supply_candidates(rules, deck, ls, k)[:12] if AD._usable(rules, raw, c)]
    pool = [c for c in dict.fromkeys(pool) if c not in deck]
    out = []
    for _ in range(n * 4):
        if not movable or not pool or len(out) >= n:
            break
        a, b = rng.choice(movable), rng.choice(pool)
        new = [b if c == a else c for c in deck]
        if legal(rules, new) and new not in out:
            out.append(new)
    return out


def _score(r):
    return (r["kill"], r["reach"])


def objective_score(spec: "DeckSpec", cheat: dict, fair: dict | None) -> tuple:
    """山登りの目的関数。mix は山札可視と公平のキル率の平均（同点は到達で）。"""
    if spec.objective == "fair":
        return _score(fair)
    if spec.objective == "mix":
        return ((cheat["kill"] / cheat["n"] + fair["kill"] / fair["n"]) / 2, (cheat["reach"] + fair["reach"]))
    return (cheat["kill"] / cheat["n"], cheat["reach"])


def eval_deck(rules, deck, entries, seeds, cache, spec: "DeckSpec", *, width, fair_width, certs, need_fair: bool) -> dict:
    kw = dict(certs=certs, workers=spec.workers)
    c = best_through(rules, deck, entries, seeds, cache, width=width, info="cheat", finish=spec.finish, **kw)
    f = through(rules, deck, entries, seeds, cache, width=fair_width, info="fair", finish=("fair",), **kw) if need_fair else None
    return {"cheat": c, "fair": f}


def run_group(rules, entries: list[str], spec: DeckSpec, cache: Cache, *, certs: dict, base_deck: list[str] | None = None, raw: dict | None = None, log=print) -> dict | None:
    """入口の組 entries（先頭の M で中核を決め、全部を併用して測る）から最良のデッキを探して返す（TimeUp は呼び出し側）。base_deck があれば元デッキも案に加えて並べる。"""
    raw = raw if raw is not None else B._raw_cards(rules)
    ls = L.load(entries[0])
    designs = {k: v for k, v in AD.design_decks(rules, ls, raw=raw).items() if legal(rules, v)}
    if base_deck:
        designs = {"base": list(base_deck), **designs}
    if not designs:
        return None
    rng = random.Random(spec.seed)
    need = spec.objective in ("fair", "mix")
    sseeds = range(300, 300 + spec.screen_n)
    ev = lambda d, seeds, w, fw, nf: eval_deck(rules, d, entries, seeds, cache, spec, width=w, fair_width=fw, certs=certs, need_fair=nf)
    key = lambda e: objective_score(spec, e["cheat"], e["fair"])
    scored = []
    for nm, d in designs.items():
        e = ev(d, sseeds, spec.screen_width, spec.fair_width, need)
        scored.append((key(e), nm, d, e)); log(f"screen {entries} {nm} cheat {e['cheat']['kill']}/{e['cheat']['n']} fair {e['fair'] and e['fair']['kill']}")
    scored.sort(key=lambda t: t[0], reverse=True)
    _, nm, cur, ce = scored[0]
    trail = [nm]
    for step in range(spec.steps):
        best = None
        for nd in neighbors(rules, cur, ls, raw, rng, spec.per_step):
            e = ev(nd, sseeds, spec.screen_width, spec.fair_width, need)
            if key(e) > key(ce) and (best is None or key(e) > key(best[1])):
                best = (nd, e)
        if not best:
            break
        cur, ce = best; trail.append(f"swap{step + 1}"); log(f"climb {entries} {trail[-1]} cheat {ce['cheat']['kill']}/{ce['cheat']['n']}")
    row = {"entries": entries, "design": nm, "trail": trail, "deck": cur, "screen": ce["cheat"], "objective": spec.objective}
    cseeds = range(100, 100 + spec.confirm_n)
    ce = ev(cur, cseeds, spec.confirm_width, spec.fair_width, True)   # 確認は常に山札可視と公平の両方
    row["cheat"], row["fair"] = ce["cheat"], ce["fair"]
    if base_deck and nm != "base":
        be = ev(list(base_deck), cseeds, spec.confirm_width, spec.fair_width, True)
        row["base_cheat"], row["base_fair"] = be["cheat"], be["fair"]
    return row


def save_row(row: dict, out_dir: Path) -> Path:
    """案のデッキを data/decks/auto/through_<入口>_<案>.yaml に書く（既存デッキは書き換えない）。"""
    import yaml
    g = row["entries"]
    tag = "_".join(x.replace("/", "_") for x in g)
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = "" if row.get("objective", "cheat") == "cheat" else f"__{row['objective']}"   # 山登りの基準が公平/混合の案は別名
    p = out_dir / f"through_{tag}_{row['design']}{suffix}.yaml"
    p.write_text(yaml.safe_dump({"name": p.stem, "note": f"autodeck_through の案。入口 {','.join(g)}、{'→'.join(row['trail'])}。通し4Tキル(山札可視) {row['cheat']['kill_rate']}",
                                 "entry": ",".join(g), "deck": row["deck"]}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return p


def pending_groups(entry_names, deck_dir: Path, rows: list, first: list[str] | None = None, limit: int = 1, objective: str = "cheat") -> list[list[str]]:
    """まだ案の無い入口の組（発見で今日採用された入口を先に）。1回の実行で回す数を limit に絞り、日をまたいで少しずつ消化する。objective ごとに別に数える。"""
    done = {"_".join(x.replace("/", "_") for x in r["entries"]) for r in rows if r.get("objective", "cheat") == objective}
    if objective == "cheat":
        done |= {p.stem.split("_", 1)[1].rsplit("_", 1)[0] for p in deck_dir.glob("through_*.yaml") if "__" not in p.stem}
    order = list(dict.fromkeys(list(first or []) + sorted(entry_names)))
    out = []
    for e in order:
        if e.endswith("_v1") or "_".join(e.replace("/", "_").split()) in done:
            continue
        out.append([e])
        if len(out) >= limit:
            break
    return out


def compare_objectives(rows: list) -> list[dict]:
    """同じ入口を基準(山札可視/公平)ごとに選んだ案の比較。最終の公平の通しキル率(fair)と可視(cheat)、選ばれたデッキが同じかを並べる。"""
    by: dict = {}
    for r in rows:
        by.setdefault(",".join(r["entries"]), {})[r.get("objective", "cheat")] = r
    out = []
    for ent, d in sorted(by.items()):
        item = {"entries": ent}
        for o, r in d.items():
            f, c = r.get("fair"), r["cheat"]
            item[o] = {"design": r["design"], "trail": r["trail"], "cheat": f"{c['kill']}/{c['n']}", "fair": f"{f['kill']}/{f['n']}" if f else None}
        if len(d) > 1:
            item["same_deck"] = len({tuple(sorted(r["deck"])) for r in d.values()}) == 1
        out.append(item)
    return out
