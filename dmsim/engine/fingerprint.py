"""局面の指紋（粒度つき）。探索・ループ検出・到達探索が使う「同じ局面か」の判定を1か所にまとめる。

level:
  "state" … 置換表用。骨格（engine.loop.abstract）＋各ゾーンの札の名前の多重集合（同名札の選び分けは区別しない）。
            reduce=True（既定）なら、効果の解決の途中でない（未解決の task・待機中の解決がない）選択点では「直前の答え」を
            外す。誘発の順序違いなど、同じ局面に合流する手順を1つにまとめる（対称性の縮約）。
  "lap"   … 周の終わりの指紋。戻る部分（場・墓地の札の名前、手札・マナ・相手の盾の枚数）と、進む部分（山札の枚数、最後の要素）。
  "min"   … ループ成立用の最小部品。(自分の場の札の名前の多重集合, 墓地の札の種類の集合)。
closes(a, b): "lap" の指紋で、b が a 以上に戻っている（山札以外が同じで、山札が a 以上）。
restores(a, b): "min" の指紋で、b が a の部品を元と同じだけ揃えている（場は a を含む多重集合、墓地は a の種類を含む）。
net_changed(a, b, player): 局面 a から b で、自分の資源（墓地以外）が減らず、どこかが変わった（何も変わらない繰り返しを除く）。
closes と restores の違い: closes は「周の終わりが起点と全部同じ（山札だけ増減可）」の厳密な閉路、restores は「最小部品が残る」成立判定。
札の名前・効果の名前は書かない（札の定義IDは値として使うだけ）。
"""
from __future__ import annotations

from collections import Counter

from .loop import abstract

QUIET_KINDS = ("attack", "main", "charge")   # 効果の解決の途中でない通常の選択点


def _quiet(eng) -> bool:
    s = eng.s
    return not s.tasks and not s.pending and (s.waiting is None or s.waiting["kind"] in QUIET_KINDS)


def fingerprint(eng, player: int = 0, level: str = "state", *, reduce: bool = True) -> tuple:
    s = eng.s
    if level == "lap":
        names = lambda z, p=player: tuple(sorted(s.cards[c].defn for c in eng.zlist(z, p)))
        board = tuple(sorted(s.cards[c].defn for c in eng.bz_tops()))
        return (board, names("graveyard"), len(eng.zlist("hand", player)), len(eng.zlist("mana", player)),
                len(eng.zlist("shield", 1 - player)), len(eng.zlist("deck", player)))
    if level == "min":
        return (tuple(sorted(s.cards[c].defn for c in eng.bz_tops() if s.cards[c].controller == player)),
                frozenset(s.cards[c].defn for c in eng.zlist("graveyard", player)))
    if level != "state":
        raise ValueError(f"unknown level: {level}")
    h, ctr = abstract(eng, "in_turn")
    zs = tuple(tuple(sorted(s.cards[c].defn for c in eng.zlist(z, p))) for p in (0, 1)
               for z in ("deck", "graveyard", "hand", "mana", "shield"))
    last = () if (reduce and _quiet(eng)) else tuple(tuple(x.get("keys", ())) for x in eng.log[-1:])
    return (h, tuple(sorted(ctr.items())), zs, last)


def closes(a: tuple, b: tuple) -> bool:
    """"lap" の指紋 b が a 以上に戻っている: 山札以外が同じで、山札が a 以上。"""
    return a[:-1] == b[:-1] and b[-1] >= a[-1]


def restores(a: tuple, b: tuple) -> bool:
    """"min" の指紋 b が a の最小部品を元と同じだけ揃えている（場の札は a を含む多重集合、墓地は a の札の種類を含む）。"""
    ca, cb = Counter(a[0]), Counter(b[0])
    return all(cb[k] >= v for k, v in ca.items()) and b[1] >= a[1]


def net_changed(a, b, player: int = 0) -> bool:
    """局面 a から b で、自分の資源（墓地以外）が減らず、どこかの枚数が変わった。"""
    zs = ("deck", "hand", "graveyard", "mana", "shield")
    za = [len(a.zlist(z, p)) for p in (player, 1 - player) for z in zs]
    zb = [len(b.zlist(z, p)) for p in (player, 1 - player) for z in zs]
    own = [i for i, z in enumerate(zs) if z != "graveyard"]
    return za != zb and all(zb[i] >= za[i] for i in own)
