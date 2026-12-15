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
    kw = dict(certs=certs, workers=spec.workers, finish=spec.finish)
    sseeds = range(300, 300 + spec.screen_n)
    scored = []
    for nm, d in designs.items():
        s = best_through(rules, d, entries, sseeds, cache, width=spec.screen_width, info="cheat", **kw)
        scored.append((_score(s), nm, d, s)); log(f"screen {entries} {nm} {s['kill']}/{s['n']} reach {s['reach']}")
    scored.sort(key=lambda t: t[0], reverse=True)
    _, nm, cur, cs = scored[0]
    trail = [nm]
    for step in range(spec.steps):
        best = None
        for nd in neighbors(rules, cur, ls, raw, rng, spec.per_step):
            s = best_through(rules, nd, entries, sseeds, cache, width=spec.screen_width, info="cheat", **kw)
            if _score(s) > _score(cs) and (best is None or _score(s) > _score(best[1])):
                best = (nd, s)
        if not best:
            break
        cur, cs = best; trail.append(f"swap{step + 1}"); log(f"climb {entries} {trail[-1]} {cs['kill']}/{cs['n']}")
    row = {"entries": entries, "design": nm, "trail": trail, "deck": cur, "screen": cs}
    cseeds = range(100, 100 + spec.confirm_n)
    row["cheat"] = best_through(rules, cur, entries, cseeds, cache, width=spec.confirm_width, info="cheat", **kw)
    if base_deck and nm != "base":
        row["base_cheat"] = best_through(rules, list(base_deck), entries, cseeds, cache, width=spec.confirm_width, info="cheat", **kw)
    if spec.with_fair:
        row["fair"] = through(rules, cur, entries, cseeds, cache, width=spec.confirm_width, info="fair", certs=certs, workers=spec.workers, finish=("fair",))
    return row


def save_row(row: dict, out_dir: Path) -> Path:
    """案のデッキを data/decks/auto/through_<入口>_<案>.yaml に書く（既存デッキは書き換えない）。"""
    import yaml
    g = row["entries"]
    tag = "_".join(x.replace("/", "_") for x in g)
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"through_{tag}_{row['design']}.yaml"
    p.write_text(yaml.safe_dump({"name": p.stem, "note": f"autodeck_through の案。入口 {','.join(g)}、{'→'.join(row['trail'])}。通し4Tキル(山札可視) {row['cheat']['kill_rate']}",
                                 "entry": ",".join(g), "deck": row["deck"]}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return p


def pending_groups(entry_names, deck_dir: Path, rows: list, first: list[str] | None = None, limit: int = 1) -> list[list[str]]:
    """まだ案の無い入口の組（発見で今日採用された入口を先に）。1回の実行で回す数を limit に絞り、日をまたいで少しずつ消化する。"""
    done = {"_".join(x.replace("/", "_") for x in r["entries"]) for r in rows}
    done |= {p.stem.split("_", 1)[1].rsplit("_", 1)[0] for p in deck_dir.glob("through_*.yaml")}
    order = list(dict.fromkeys(list(first or []) + sorted(entry_names)))
    out = []
    for e in order:
        if e.endswith("_v1") or "_".join(e.replace("/", "_").split()) in done:
            continue
        out.append([e])
        if len(out) >= limit:
            break
    return out
