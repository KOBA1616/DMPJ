"""Mから逆算したターンごとの中間目標の共通の入口（2026-12-16）。

入口 M（LoopSpec.minimal の述語）と締め切り（自分の何ターン目までに M に届くか）から、
「各ターンの終わりに最低限そろっているべき枚数」をゾーンごとに逆算する。
例: マナ3が要る M を自分の4ターン目に満たすなら、3ターン目の終わりにマナ2、2ターン目の終わりにマナ1。

逆算の規則（必要条件）: ゾーン z に n 枚要り、1ターンに増やせるのが cap[z] 枚までなら、
締め切りまでに残る自分のターンが r のとき、今のターンの終わりに n − cap[z] × r 枚は要る。
手札に名前で要る札（起点で唱える札）は、そのコストのマナも中間目標に足す（M の判定そのものには入れない）。

使い方（探索の種類に依らない。山札可視の reach_target も公平の fair_reach も、goal を受け取る口はどちらも同じ）:
  sch = Schedule.from_preds(minimal, rules)              # ゾーンごとの必要枚数とマナ
  sch.need(remaining=2)                                  # {ゾーン: 枚数}（0 以下は除く）
  sch.milestones(deadline_own_turn=4)                    # [{"own_turn": t, "need": {...}}]（表示・経路の段に使う）
  ScheduleGoal(base_goal, sch, deadline, count=...)      # 判定は base_goal のまま、導き(fraction)に中間目標を足す
評価層の窓口は eval.reach_bound.make_goal（MinimalGoal と組み合わせる）。

既存の逆算（discovery/backplan.py の部品ごとの手段の計画、plan/stagegen.py の段の鎖）とは役割が違う:
backplan は「どの札で出すか」、stagegen は「どの順に揃えるか」、ここは「いつまでに何枚」（時間の締め切り）。
"""
from __future__ import annotations

from dataclasses import dataclass, field

CAPS = {"mana": 1, "hand": 2, "graveyard": 2, "bz": 2, "shield": 1}   # 1ターンに増やせる枚数の目安（チャージ1・引き1＋α）


@dataclass
class Schedule:
    needs: dict                                   # {ゾーン: M で要る枚数の合計}（マナは mana_need を含む）
    caps: dict = field(default_factory=lambda: dict(CAPS))

    @classmethod
    def from_preds(cls, preds, rules=None, me: int = 0, caps: dict | None = None, cast_mana: bool = True) -> "Schedule":
        """preds: LoopSpec.minimal の述語（Pred）。下限(>=)で自分のものだけ見る。zones（どこでもよい）は数えない。"""
        own = [p for p in preds if p.op == ">=" and p.owner == me and p.zone]
        needs: dict = {}
        for p in own:
            if p.zone != "mana":
                needs[p.zone] = needs.get(p.zone, 0) + p.n
        mana = max((p.n for p in own if p.zone == "mana"), default=0)
        if cast_mana and rules is not None:
            mana = max([mana] + [rules.cards[p.match["name"]].cost or 0 for p in own
                                 if p.zone == "hand" and p.match.get("name") in rules.cards])
        if mana:
            needs["mana"] = mana
        return cls(needs, {**CAPS, **(caps or {})})

    def need(self, remaining: int) -> dict:
        """締め切りまでに残る自分のターンが remaining のとき、今のターンの終わりに要る枚数 {ゾーン: 枚数}。"""
        out = {z: n - self.caps.get(z, 99) * remaining for z, n in self.needs.items()}
        return {z: k for z, k in out.items() if k > 0}

    def milestones(self, deadline_own_turn: int) -> list[dict]:
        """自分の1〜締め切りターンそれぞれの終わりの中間目標。最後は M のゾーン合計そのもの。"""
        return [{"own_turn": t, "need": self.need(deadline_own_turn - t)} for t in range(1, deadline_own_turn + 1)]


def remaining_own_turns(eng, deadline: int, me: int = 0) -> int:
    """今のターンより後、通しターン deadline までに来る自分のターンの数。"""
    tn, active = eng.s.turn, eng.s.active
    mine = tn % 2 if active == me else (tn + 1) % 2
    return sum(1 for k in range(tn + 1, deadline + 1) if k % 2 == mine)


class ScheduleGoal:
    """到達の判定は base（met/fraction を持つ目標）のまま、探索の導きに中間目標を足す。
    fraction = (base の充足率 + w × 今のターンの中間目標の充足率) / (1 + w)。
    count(eng, ゾーン) はゾーンの「M に数える枚数」（評価層が述語の数え方で渡す。マナは枚数）。"""

    def __init__(self, base, schedule: Schedule, deadline: int, count, me: int = 0, w: float = 1.0):
        self.base, self.schedule, self.deadline, self.count, self.me, self.w = base, schedule, deadline, count, me, w

    def met(self, eng) -> bool:
        return self.base.met(eng)

    def need_now(self, eng) -> dict:
        return self.schedule.need(remaining_own_turns(eng, self.deadline, self.me))

    def schedule_fraction(self, eng) -> float:
        need = self.need_now(eng)
        if not need:
            return 1.0
        return sum(min(self.count(eng, z), k) for z, k in need.items()) / sum(need.values())

    def fraction(self, eng) -> float:
        return (self.base.fraction(eng) + self.w * self.schedule_fraction(eng)) / (1 + self.w)
