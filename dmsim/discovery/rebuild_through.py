"""組み直し案を、開幕からの通し4Tキル率(eval.api.measure_kill)で評価して選ぶ（S5。発見 → 検証 → 通し評価 → 組み直しを1本の型でつなぐ）。

  rep = rebuild_through(rules, deck, entries, certs=auto_entries(), spec=RebuildSpec())
  rep.best  # 元より通しキル率が上がり、案の95%区間の下端が元の値以上の案の名前（無ければ None）
1) 絞り込み: rebuild_supply の案を狭い幅・少ない局で測り順位づけ。2) 確認: 元と上位案を同じ局で山札可視・公平の両方で測り直す。
保存（data/decks/auto/）は呼び出し側（tools/rebuild_through.py）。ここは測って返すだけ。局は絞り込み 300〜、確認 100〜（台本の基準局 1〜5 と重ならない）。"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from ..eval import loop_entry as L
from ..eval import reach_bound as RB
from ..eval.api import KillSettings, KillSummary, measure_kill_with
from .rebuild_supply import rebuild as supply_rebuild


@dataclass(frozen=True)
class RebuildSpec:
    """組み直し探索の条件。通しキル率の条件は cheat（山札可視の上限）と fair を KillSettings で持つ。"""
    finish: tuple[str, ...] = ("script", "direct")
    screen_n: int = 32
    screen_width: int = 100
    confirm_n: int = 100
    confirm_width: int = 300
    top: int = 2
    with_fair: bool = True
    kinds: tuple[str, ...] = ("mill", "draw", "ramp", "cheat")
    swaps: tuple[int, ...] = (4, 8)
    workers: int | None = 4
    tag: str = "x"

    def cheat(self, width: int) -> KillSettings:
        return KillSettings(info="cheat", width=width, finish=self.finish, workers=self.workers)


@dataclass
class RebuildReport:
    decks: dict                                   # 案の名前 -> デッキ（base は元）
    screen: list = field(default_factory=list)    # [(kill, reach, 名前)] 降順
    confirm: dict = field(default_factory=dict)   # 名前 -> {"cheat": KillSummary, "fair": KillSummary|None, "reach_bound_within4": float}
    best: str | None = None

    def as_dict(self) -> dict:
        def s(k: KillSummary | None):
            return None if k is None else {"n": k.n, "reach": k.reach, "kill": k.kill, "kill_rate": k.kill_rate, "kill_ci": list(k.kill_ci), "best_finish": k.best_finish}
        return {"screen": self.screen, "best": self.best,
                "confirm": {n: {"cheat": s(c["cheat"]), "fair": s(c.get("fair")), "reach_bound_within4": c.get("reach_bound_within4")} for n, c in self.confirm.items()}}


def variants_of(rules, deck: list[str], entry: str, spec: RebuildSpec) -> dict:
    ls = L.load(entry)
    out = {"base": list(deck)}
    for kind in spec.kinds:
        for ns in spec.swaps:
            d = supply_rebuild(rules, list(deck), ls, kind, n_swap=ns)
            if d != list(deck):
                out[f"{kind}{ns}"] = d
    return out


def rebuild_through(rules, deck: list[str], entries: list[str], *, certs: dict | None = None, spec: RebuildSpec | None = None, log=print, measure=measure_kill_with) -> RebuildReport:
    spec = spec or RebuildSpec()
    decks = variants_of(rules, deck, entries[0], spec)
    rep = RebuildReport(decks=decks)
    for name, d in decks.items():
        s, _ = measure(rules, d, entries, range(300, 300 + spec.screen_n), replace(spec.cheat(spec.screen_width), save=f"rt-{spec.tag}-screen-{name}"), certs=certs)
        rep.screen.append((s.kill, s.reach, name))
        log(f"screen {name} kill={s.kill}/{s.n} reach={s.reach}")
    rep.screen.sort(reverse=True)
    names = ["base"] + [n for _, _, n in rep.screen if n != "base"][: spec.top]
    seeds = range(100, 100 + spec.confirm_n)
    for name in names:
        c = {"cheat": measure(rules, decks[name], entries, seeds, replace(spec.cheat(spec.confirm_width), save=f"rt-{spec.tag}-cheat-{name}"), certs=certs)[0], "fair": None}
        if spec.with_fair:
            c["fair"] = measure(rules, decks[name], entries, seeds, replace(spec.cheat(300).fair(), save=f"rt-{spec.tag}-fair-{name}"), certs=certs)[0]
        c["reach_bound_within4"] = round(RB.summarize(RB.reach_bound(rules, entries[0], range(1, 61), width=60, deck=decks[name]))["within4"], 4)
        rep.confirm[name] = c
        log(f"confirm {name} cheat={c['cheat'].kill_rate} fair={c['fair'] and c['fair'].kill_rate}")
    b = rep.confirm["base"]["cheat"]
    for name in names[1:]:
        k = rep.confirm[name]["cheat"]
        if k.kill_rate > b.kill_rate and k.kill_ci[0] >= b.kill_rate:
            rep.best = name if rep.best is None or k.kill_rate > rep.confirm[rep.best]["cheat"].kill_rate else rep.best
    return rep
