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
    """札の効果の種類（名前を使わない）: カードタイプ・文明・コスト・パワー・種族、能力の種別と、その能力が見る出来事（移動の行き先・元・主語）の集合。
    能力が無い札は空になり、同じく能力の無い札と同じ種類になる。card は CardDef。"""
    abs_ = []
    for f in [card] + list(getattr(card, "faces", []) or []):
        for a in f.abilities:
            w = a.get("when") or {}
            abs_.append((a.get("kind"), w.get("event"), w.get("from"), w.get("to"), w.get("subject")))
    # 効果の対象条件（コスト以下・文明・種族・パワー）で選ばれ方が変わるので、それらも鍵に入れる
    return (tuple(card.types), tuple(sorted(card.civs)), card.cost, card.power, tuple(sorted(card.races)), tuple(sorted(abs_, key=str)))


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


# ---- ゾーンごとの区別の段階（墓地に限らない） ----
ZONE_LEVELS = {   # ゾーンごとに選べる段階（粗い順）。マナは文明と枚数で効き、シールドは枚数だけを見る
    "graveyard": ("count", "type", "effect", "name"),
    "hand": ("count", "type", "effect", "name"),
    "deck": ("count", "type", "effect", "name"),
    "mana": ("count", "civ", "name"),
    "shield": ("count",),
}


def key_fns(rules) -> dict:
    """段階ごとの鍵（札ID → まとまり）。name は札そのもの、count は全部同じ。"""
    return {"count": lambda k: 0, "type": lambda k: tuple(rules.cards[k].types), "civ": lambda k: tuple(sorted(rules.cards[k].civs)),
            "effect": lambda k: effect_signature(rules.cards[k]), "name": lambda k: k}


def fold_zone(cards: list[str], required, key) -> list[str]:
    """1つのゾーンの札を、必要部品（1枚ずつ）を残して、鍵が同じ札の中で最も多い札に置き換える。"""
    required = frozenset(required)
    fod, seen = Counter(), set()
    for k in cards:
        if k in required and k not in seen:
            seen.add(k)
        else:
            fod[k] += 1
    groups: dict = {}
    for k, n in fod.items():
        groups.setdefault(key(k), Counter())[k] += n
    out, seen = [], set()
    for k in cards:
        if k in required and k not in seen:
            seen.add(k)
            out.append(k)
        else:
            out.append(groups[key(k)].most_common(1)[0][0])
    return out


def fold_board(zones: dict[str, list[str]], levels: dict[str, str], required: dict[str, set], keys: dict) -> dict[str, list[str]]:
    """各ゾーンを levels の段階まで畳んだ盤面。levels に無いゾーンと name の段階はそのまま。"""
    out = {}
    for z, cards in zones.items():
        lv = levels.get(z, "name")
        out[z] = list(cards) if lv == "name" else fold_zone(cards, required.get(z, ()), keys[lv])
    return out


def minimal_levels(make, zones: dict[str, list[str]], origin_key: str, keys: dict, *, required: dict | None = None,
                   signature=None, zone_levels=ZONE_LEVELS) -> dict:
    """ゾーンごとに、周の種類を1つも失わない最も粗い段階を選ぶ。make(zones) -> 起点の局面、signature(eng) -> 周の種類の集合。
    ゾーンを1つずつ、粗い段階から試し、他のゾーンは今決まった段階のまま。戻り: {levels, signatures, folded}。"""
    required = required or {}
    base = signature(make(zones))
    levels, sigs = {}, {"name": base}
    if not base:
        return {"levels": None, "signatures": sigs, "folded": zones}
    for z in zones:
        for lv in zone_levels.get(z, ("name",)):
            if lv == "name":
                break
            trial = fold_board(zones, {**levels, z: lv}, required, keys)
            if trial[z] == list(zones[z]):
                levels[z] = lv
                break
            sg = signature(make(trial))
            sigs[(z, lv)] = sg
            if sg >= base:
                levels[z] = lv
                break
        levels.setdefault(z, "name")
    return {"levels": levels, "signatures": sigs, "folded": fold_board(zones, levels, required, keys)}
