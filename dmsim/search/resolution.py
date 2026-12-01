"""墓地の穴埋め（必要部品以外の札）にどこまでの解像度が要るかを測る。

墓地の中身は完全一致でなくてよい（ループの差分として扱う）が、どの札が「区別されなくてよい穴埋め」で、どの札が
「周の種類を変える札」かを、札の名前を使わずに調べる: 墓地の穴埋め1枚を基準の穴埋めに置き換えて、周の種類
（山札の差・穴埋めの差の集合）が変わるかを見る。変わらない札は基準と同じ種類に畳める（解像度が要らない）。
全部の穴埋めを基準に置き換えて種類が同じなら、最小盤面は「必要部品＋基準の穴埋めn枚」の形で書ける。"""
from __future__ import annotations

from collections import Counter

from . import compose as C
from . import lapplan as LP


def lap_signature(eng, origin_key: str, *, required: frozenset, player: int = 0, max_nodes: int = 1500) -> frozenset:
    """起点の1周で行ける清潔な周の種類の集合 {(山札の差, 穴埋めの差)}。穴埋めは required 以外の墓地の札の枚数。"""
    ts = LP.lap_types(eng, origin_key, player=player, max_nodes=max_nodes, required=required)
    return frozenset((t["delta_deck"], t["delta_fodder"]) for t in ts)


def fodder_resolution(make, graveyard: list[str], origin_key: str, *, required=None, reference=None, player: int = 0, max_nodes: int = 1500) -> dict:
    """make(graveyard の札IDの並び) -> 起点の局面。required: 必要部品の札ID（既定: 墓地に1枚だけの札）。
    reference: 基準の穴埋め（既定: 穴埋めで最も多い札）。戻り: {required, reference, base(周の種類), classes{札: same|differs},
    collapsible(全穴埋めを基準に置き換えても同じ種類か), collapsed(その時の周の種類)}。"""
    gm = Counter(graveyard)
    required = frozenset(k for k, v in gm.items() if v == 1) if required is None else frozenset(required)
    fod = Counter({k: v - (1 if k in required else 0) for k, v in gm.items() if v - (1 if k in required else 0) > 0})
    if not fod:
        return {"required": sorted(required), "reference": None, "base": set(), "classes": {}, "collapsible": True, "collapsed": set()}
    ref = reference or fod.most_common(1)[0][0]
    sig = lambda gy: lap_signature(make(gy), origin_key, required=required, player=player, max_nodes=max_nodes)
    base = sig(list(graveyard))
    classes = {}
    for c in fod:
        if c == ref:
            continue
        gy = list(graveyard)
        gy.remove(c)
        gy.append(ref)
        v = sig(gy)
        classes[c] = "unknown" if not base or not v else ("same" if v == base else "differs")   # 周が1つも見つからない時は決められない（予算不足）
    # 必要部品は1枚ずつ残し、穴埋め（2枚目以降を含む）を全部基準にする
    collapsed = sig(_collapse(graveyard, required, ref))
    return {"required": sorted(required), "reference": ref, "base": set(base), "classes": classes,
            "collapsible": bool(base) and collapsed == base and all(v == "same" for v in classes.values()), "collapsed": set(collapsed)}


def _collapse(graveyard: list[str], required: frozenset, ref: str) -> list[str]:
    out, seen = [], set()
    for k in graveyard:
        if k in required and k not in seen:
            seen.add(k)
            out.append(k)
        else:
            out.append(ref)
    return out


LEVELS = ("count", "type", "effect", "name")   # 区別の細かさ: 枚数だけ < カードタイプ < 効果の種類 < 名前


def effect_signature(card) -> tuple:
    """札の効果の種類（名前を使わない）: カードタイプ、能力の種別と、その能力が見る出来事（移動の行き先・元・主語）の集合。
    能力が無い札は空になり、同じく能力の無い札と同じ種類になる。card は CardDef。"""
    abs_ = []
    for f in [card] + list(getattr(card, "faces", []) or []):
        for a in f.abilities:
            w = a.get("when") or {}
            abs_.append((a.get("kind"), w.get("event"), w.get("from"), w.get("to"), w.get("subject")))
    return (tuple(card.types), tuple(sorted(abs_, key=str)))


def canonical_graveyard(graveyard: list[str], required, level: str, type_of, effect_of=None) -> list[str]:
    """穴埋めの区別を level まで粗くした墓地。必要部品は1枚ずつ残し、穴埋め（2枚目以降を含む）を基準の札へ置き換える:
    count=全穴埋めを1種の基準に、type=カードタイプごとに最も多い札に、effect=効果の種類ごとに最も多い札に、name=そのまま。
    type_of / effect_of(札ID) はそれぞれのまとまりの鍵を返す。"""
    required = frozenset(required)
    if level == "name":
        return list(graveyard)
    fod = Counter()
    seen = set()
    for k in graveyard:
        if k in required and k not in seen:
            seen.add(k)
        else:
            fod[k] += 1
    if not fod:
        return list(graveyard)
    if level == "count":
        ref = {k: fod.most_common(1)[0][0] for k in fod}
    else:
        by_type: dict = {}
        for k, n in fod.items():
            by_type.setdefault((effect_of if level == "effect" else type_of)(k), Counter())[k] += n
        ref = {k: by_type[(effect_of if level == "effect" else type_of)(k)].most_common(1)[0][0] for k in fod}
    out, seen = [], set()
    for k in graveyard:
        if k in required and k not in seen:
            seen.add(k)
            out.append(k)
        else:
            out.append(ref[k])
    return out


def minimal_level(make, graveyard: list[str], origin_key: str, type_of, effect_of=None, *, required=None, player: int = 0, max_nodes: int = 1500) -> dict:
    """周の種類が元の墓地の周を1つも失わない、最も粗い区別の段階を返す（探索の予算が限られるので、増える分は許す）。戻り: {level, signatures{段階: 周の種類}, required}。
    count（枚数だけ）で足りれば穴埋めは枚数だけ持てばよく、type で足りればカードタイプごとの枚数、name が要れば名前まで要る。
    元の墓地で周が1つも見つからない時は level=None（予算不足）。"""
    gm = Counter(graveyard)
    req = frozenset(k for k, v in gm.items() if v == 1) if required is None else frozenset(required)
    sigs = {}
    for lv in ("name", "count", "type") + (("effect",) if effect_of else ()):
        gy = canonical_graveyard(graveyard, req, lv, type_of, effect_of)
        if lv != "name" and gy == list(graveyard):
            sigs[lv] = sigs["name"]
            continue
        sigs[lv] = lap_signature(make(gy), origin_key, required=req, player=player, max_nodes=max_nodes)
    if not sigs["name"]:
        return {"level": None, "signatures": sigs, "required": sorted(req)}
    level = next(lv for lv in LEVELS if lv in sigs and sigs[lv] >= sigs["name"])   # 予算が限られると周を取りこぼすので、元の周を1つも失わなければ同じ段階とみなす
    return {"level": level, "signatures": sigs, "required": sorted(req)}
