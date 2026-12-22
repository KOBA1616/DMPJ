"""入口の最小盤面 M の検証を補う道具（2026-12-22。needs_more_laps は discovery.killrate.auto_entries が既定で使う。ほかは点検用）。

今の証明書の検証（search.compose.check_certificate）は「場の札の名前と墓地の札の種類が戻り、同じ起点の手をもう一度選べる」を見る。
同じ札が2枚あれば、1枚使っても（1体攻撃しても）名前と起点は残るので、元に戻っていないのに1〜2周ぶん通る。
  needs_more_laps … 証明書の周の数が、M が求める起点の札の枚数以下か（エンジンを動かさない軽い判定。到達の目標から見かけのループを外す）
  lap_evidence … 起点の札の枚数より多く回ったか、2周目以降に M の札が減っていないかを見る（見かけのループを落とす）
  origin_cost  … 証明書の起点の手に払うマナの枚数（M に無いマナの条件を導く）
  ExtraGoal    … M の条件に、未タップのマナ・勝ち手段の札が使える所にあることを足した到達目標（met / fraction。探索にそのまま渡せる）
札の名前での分岐は持たない。"""
from __future__ import annotations

from ..search.api import compose as C
from ..search.api import origin_key
from . import loop_entry as L


def needs_more_laps(ls, cert: dict | None) -> bool:
    """見かけのループか: 証明書の周の数が、M が求める起点の札の枚数以下（1枚ずつ使っただけでも同じ記録になる）なら True。
    M と証明書だけを見る軽い判定。起点の無い記録・手の無い証明書は判定できないので False（外さない）。"""
    if not cert or not cert.get("origin") or not cert.get("moves"):
        return False
    kind, cid = (origin_key(cert["origin"]).split(":") + [""])[:2]
    zone = "bz" if kind == "attack" else "hand"
    copies = sum(p.n for p in ls.minimal if p.owner == 0 and p.op != "<=" and p.zone == zone and (p.match or {}).get("name") == cid)
    return (int(cert.get("laps") or 0) if cert.get("inner") else len(cert["moves"])) <= copies


def _to_origin(eng, k: str, limit: int = 60):
    """入口の局面から、起点 k を選べる決定まで進める（パスがあればパス）。着かなければ None。"""
    e = eng.clone()
    for _ in range(limit):
        d = e.advance()
        if d is None or e.s.result:
            return None
        ks = [o["key"] for o in d["options"]]
        if k in ks:
            return e
        e.answer([ks.index("pass") if "pass" in ks else 0])
    return None


def origin_copies(eng, k: str, me: int = 0) -> int:
    """起点の手に使える同じ札の枚数。攻撃の起点は場、使う起点は手札を数える（起点の鍵の2番目が札ID）。"""
    kind, cid = (k.split(":") + [""])[:2]
    z = "bz" if kind == "attack" else "hand"
    return sum(1 for c in eng.zlist(z, me) if eng.s.cards[c].defn == cid and (z != "bz" or eng.s.cards[c].controller == me))


def lap_evidence(rules, ls, cert: dict) -> dict:
    """証明書が「元に戻るループ」の証拠になっているか。戻り: {ok, laps, copies, short, why}。
    - copies: 起点の札の枚数（why=replay は証明書が今のエンジンで最後まで再生できない）。周の数が copies 以下なら、同じ札を1枚ずつ使っただけでも同じ記録になるので証拠にしない（why=copies）。
    - short: 2周目以降の終わりで、1周目の終わりより M の札が減っている周（why=declining。周ごとに使い減らしている）。
    - 1手の中で回る型（inner）は、繰り返しの回数を周の数として copies とだけ比べる。"""
    k = origin_key(cert["origin"])
    e = _to_origin(L.build(rules, ls, int(cert.get("seed", 1))), k)
    if e is None:
        return {"ok": False, "laps": 0, "copies": None, "short": None, "why": "origin"}
    copies = origin_copies(e, k)
    if cert.get("inner"):
        n = int(cert.get("laps") or 0)
        return {"ok": n > copies, "laps": n, "copies": copies, "short": None, "why": None if n > copies else "copies"}
    own = [p for p in ls.minimal if p.owner == 0 and p.op != "<="]
    seq, cur, won = [], e, False
    for keys in cert["moves"]:
        r = C.replay(cur, k, [tuple(x) for x in keys])
        if r is None:
            break
        cur = r[0]
        if r[1] == "result":
            won = (cur.s.result or {}).get("winner") == 0
            seq.append(seq[-1] if seq else ())
            break
        seq.append(tuple(min(L.count(cur, p), p.n) for p in own))
    n = len(seq)
    short = next((i for i in range(1, n) if any(b < a for a, b in zip(seq[0], seq[i]))), None)
    why = "replay" if n < len(cert["moves"]) and not won else None if won else "copies" if n <= copies else "declining" if short is not None else None
    return {"ok": why is None, "laps": n, "copies": copies, "short": short, "why": why}


def origin_cost(rules, cert: dict | None) -> int:
    """証明書の起点の手を打つのに払うマナの枚数（使う起点は札のコスト。攻撃の起点・無料で使う起点は0）。M に入っていないマナの条件を、証明書から自動で導く。"""
    if not cert or not cert.get("origin"):
        return 0
    k = origin_key(cert["origin"]).split(":")
    if k[0] != "play" or "free" in k[2:]:
        return 0
    d = rules.cards[k[1]]
    face = next((int(x) for x in k[2:] if x.isdigit()), None)
    return int(d.faces[face].cost if face is not None and d.faces else d.cost or 0)


class ExtraGoal:
    """base（MinimalGoal など）に、同じ手番の余力の条件を足した到達目標。
    untapped: 着いた時の自分の未タップのマナ（ターンの頭でチャージ前なら +1 して数える）/ parts: [札IDの組, ...] 各組のどれか1枚が zones のどこかにある。"""

    def __init__(self, base, *, untapped: int = 0, parts=(), zones=("hand", "bz", "graveyard"), me: int = 0):
        self.base, self.untapped, self.parts, self.zones, self.me = base, untapped, [frozenset(p) for p in parts], tuple(zones), me

    def _mana(self, eng) -> int:
        from ..engine.view import tapped_of
        n = sum(1 for c in eng.zlist("mana", self.me) if not tapped_of(eng, c))
        d = eng.s.waiting if type(eng).__name__ == "Engine" else eng.advance()
        return n + (1 if d is not None and d["kind"] == "charge" and d["player"] == self.me else 0)

    def _parts(self, eng) -> int:
        from ..engine.view import defns_of
        here = {x for z in self.zones for x in defns_of(eng, z, self.me)}
        return sum(1 for p in self.parts if p & here)

    def met(self, eng) -> bool:
        return self.base.met(eng) and self._parts(eng) == len(self.parts) and (not self.untapped or self._mana(eng) >= self.untapped)

    def fraction(self, eng) -> float:
        f = self.base.fraction(eng)
        n = len(self.parts)
        if n:
            f = (4 * f + self._parts(eng) / n) / 5
        return f if self.met(eng) else min(f, 1.0) * 0.95
