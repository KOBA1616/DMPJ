"""最小のループ盤面を縮約で自動的に求める（2026-11-28）。

回る盤面（scenario の spec）と起点の攻撃から、合成手（search/compose.find_loop）が回帰を見つける限りカードを外し、
ループが成立する最小の盤面 M を出力として得る。縮約そのものは eval/shrink.shrink（1-極小）を使う。

墓地は「必要な部品＋任意の n 枚」の枚数条件で表す。残った墓地の札を filler に入れ替えても成立するなら、
その札は名前が要らず枚数だけが要る（任意枠）。入れ替えると落ちる札が必要な部品。
入口はループの最小パーツだけ（フィニッシュは段2。ユーザー定義 2026-11-14）。

  mb = minimal_board(rules, spec, "attack:<ID>:player", name="x")
  mb.spec        # 縮約後の spec（任意枠の墓地は filler が入っている）
  mb.loopspec    # 最小盤面 M を述語で持つ LoopSpec
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field

from ..base.loopspec import LoopSpec, Pred
from ..engine import scenario as sc
from ..eval import shrink as S
from ..search.api import compose as C

LOOP_KINDS = ("finite", "infinite")


def board_spec(ls, seed: int = 1) -> dict:
    """入口局面（LoopSpec）から、縮約の対象になる盤面だけの spec を作る（山札・シールドは入れない。残りは filler で埋まる）。"""
    from ..eval import loop_entry as LE
    spec = LE.entry_spec(ls, seed)
    spec["p0"] = {z: list(spec["p0"].get(z) or []) for z in ("bz", "graveyard", "hand", "mana") if spec["p0"].get(z)}
    spec.pop("deck_exact", None)
    spec.pop("deck_left", None)
    return spec


def loop_on_board(rules, origin_key: str, *, me: int = 0, laps_max: int = 1, max_nodes: int = 800, tries: int = 2,
                  kinds: tuple[str, ...] = LOOP_KINDS, cycle: bool = False, inner_keys: list | None = None, keep: set | None = None):
    """inner_keys を渡すと、探索し直さず inner ループの証明書（1手の選択列）を再生して成立を見る（縮約が速く、札名に依らない）。
    spec → 起点の攻撃から合成手の回帰（ループ）が見つかるか、の判定関数（キャッシュ付き）。cycle=True なら周の組み合わせの回帰も認める。"""
    cache: dict[str, bool] = {}

    def test(spec: dict) -> bool:
        key = json.dumps(spec, sort_keys=True, ensure_ascii=False)
        if key not in cache:
            ok = False
            try:
                e = sc.build(rules, spec)
                # 起点（攻撃・踏み倒しの使用など origin_key）が選べる選択点まで、パスで進める
                while (d := e.advance()) is not None and not (d["player"] == me and origin_key in [o["key"] for o in d["options"]]):
                    if e.s.result or d["player"] != me:
                        break
                    ks = [o["key"] for o in d["options"]]
                    e.answer([ks.index("pass") if "pass" in ks else 0])
                if d is not None and d["player"] == me and origin_key in [o["key"] for o in d["options"]]:
                    if inner_keys is not None:
                        ok = C.check_inner_certificate(e, origin_key, inner_keys, player=me, roles=(keep, set(rules.cards)) if keep is not None else None)["ok"]
                    else:
                        ok = C.find_loop(e, origin_key, player=me, laps_max=laps_max, max_nodes=max_nodes,
                                         tries=tries)["kind"] in kinds
                    if not ok and cycle and inner_keys is None:   # 周の組み合わせ（回復＋減らす）で回帰する盤面も成立とみなす。守る条件は最小盤面M（周の目録から導く）
                        from dmsim.search.api import cycles as CY
                        ok = CY.catalog_cycle(e, origin_key, player=me, budgets=(max_nodes,), rounds=1)["ok"]
            except (KeyError, StopIteration, ValueError):
                ok = False    # 外した結果、盤面を作れない配置は「成立しない」
            cache[key] = ok
        return cache[key]

    test.cache = cache
    return test


def zone_condition(spec: dict, test, filler: str, pk: str = "p0", zone: str = "graveyard") -> tuple[dict, Counter, int]:
    """ゾーン zone の札を1枚ずつ filler に入れ替えて成立するかを見る（どのゾーンにも使える共通の区別判定）。成立する札は「任意枠」
    （名前が要らず枚数だけが要る）、しない札は「必要な部品」。戻り: (任意枠を filler にした spec, 必要な部品の名前→枚数, 任意枠の枚数)。"""
    cur = json.loads(json.dumps(spec))
    required: Counter = Counter()
    any_n = 0
    for i, name in enumerate(list((cur.get(pk) or {}).get(zone, []))):
        if name == filler:
            any_n += 1
            continue
        cand = S.replaced(cur, pk, zone, i, filler)
        if test(cand):
            cur, any_n = cand, any_n + 1
        else:
            required[name] += 1
    return cur, required, any_n


def graveyard_condition(spec: dict, test, filler: str, pk: str = "p0") -> tuple[dict, Counter, int]:
    """墓地の区別判定（zone_condition の墓地版。従来の名前）。"""
    return zone_condition(spec, test, filler, pk, "graveyard")


@dataclass
class MinBoard:
    spec: dict                                   # 縮約後の盤面（任意枠は filler）
    loopspec: LoopSpec
    removed: list = field(default_factory=list)
    gy_required: Counter = field(default_factory=Counter)
    gy_any: int = 0
    hand_required: Counter = field(default_factory=Counter)   # 手札の必要な部品（捨てる札などの任意枠は名前が要らない）
    hand_any: int = 0
    tests: int = 0


def minimal_board(rules, spec: dict, origin_key: str, *, name: str = "loop", me: int = 0, test=None,
                  filler: str | None = None, order: tuple[str, ...] = S.ORDER, **kw) -> MinBoard:
    """spec から最小盤面を縮約して LoopSpec（最小盤面 M）にする。元の盤面でループが成立しなければ AssertionError。"""
    test = test or loop_on_board(rules, origin_key, me=me, **kw)
    filler = filler or spec.get("filler", "T001")
    sh = S.shrink(spec, test, order=order)
    pk = f"p{me}"
    gspec, req, any_n = graveyard_condition(sh.spec, test, filler, pk)
    gspec, hreq, hany = zone_condition(gspec, test, filler, pk, "hand")   # 手札も同じ判定（サガで捨てる札など、名前が要らない札を任意枠にする）
    preds: dict[tuple, int] = {}
    for p, z, _i, n in S.entries(gspec):
        if int(p[1]) != me or z in ("graveyard", "hand"):
            continue
        preds[(z, n)] = preds.get((z, n), 0) + 1
    minimal = [Pred(me, {"name": n}, c, ">=", zone=z) for (z, n), c in sorted(preds.items())]
    types = sorted({t for d in rules.cards.values() for t in d.types})
    for zone, rq, an in (("graveyard", req, any_n), ("hand", hreq, hany)):
        minimal += [Pred(me, {"name": n}, c, ">=", zone=zone) for n, c in sorted(rq.items())]
        if an:   # 任意の n 枚: そのゾーンの札の総数が、必要な部品＋任意枠の枚数以上
            minimal.append(Pred(me, {"types": types}, sum(rq.values()) + an, ">=", zone=zone))
    ls = LoopSpec(name=name, kind="deterministic", minimal=minimal, source={"origin": origin_key, "filler": filler})
    return MinBoard(gspec, ls, sh.removed, req, any_n, hand_required=hreq, hand_any=hany, tests=len(test.cache))


def _min_sig(mb: "MinBoard") -> tuple:
    return tuple(sorted((p.zone, json.dumps(p.match, sort_keys=True, ensure_ascii=False), p.n) for p in mb.loopspec.minimal))


def alt_minimal_boards(rules, spec: dict, origin_key: str, *, name: str = "loop", n_max: int = 6, max_orders: int = 24, **kw) -> list[MinBoard]:
    """同じループが成立する別の最小盤面 M を自動で複数列挙する（汎用。デッキ・コンボを問わない）。
    縮約は「どのゾーンの札から先に外すか」(order)で残る部品が変わるので、ゾーンの並びを変えて縮約し直し、
    部品の集合が違うものだけ残す。ループ成立の判定キャッシュは全部で共有するので2つ目以降は速い。
    到達判定は「どれかの M に届けば到達」(eval.reach_bound.AnyGoal)。先頭は既定の order の M。"""
    import itertools
    test = loop_on_board(rules, origin_key, **kw)
    zones = ("hand", "bz", "mana", "shield", "graveyard")
    orders = [S.ORDER]
    for perm in itertools.permutations(zones):
        if perm not in orders:
            orders.append(perm)
    out, seen = [], set()
    for k, order in enumerate(orders[:max_orders]):
        mb = minimal_board(rules, spec, origin_key, name=f"{name}_alt{len(out)}", test=test, order=order, **kw)
        sig = _min_sig(mb)
        if sig not in seen:
            seen.add(sig)
            out.append(mb)
            if len(out) >= n_max:
                break
    return out
