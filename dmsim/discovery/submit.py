"""盤面を指定して登録簿へ検証を依頼する窓口（2026-11-27）。

発見の経路（自動探索・人の指定・別の発見系統）によらず、同じ形で「中核の札＋入口の盤面」を渡せば、
デッキ・入口局面・候補を作って verify.register に通し、Evidence を返す。手の登録はしない（探索だけで段1に届くかを測る）。
登録簿へ書けるのは verify.register だけ（docs/registry-design.md）。落ちた候補は rejected に理由つきで残る。

  from dmsim.discovery.submit import submit_board
  ev, row = submit_board(rules, id="x", name="…", core=[{"id": "dm…", "role": "…", "part": "loop"}],
                         bz=["dm…"], graveyard=["dm…"], win="effect")
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from ..base import registry
from . import triples as X

REPO = Path(__file__).resolve().parents[2]


def build_entry(rules, *, id: str, name: str, core: list[dict], bz=(), graveyard=(), hand=(), mana: int = 5,
                budget: int = 1500, note: str = "", deck: list[str] | None = None, root: Path = REPO) -> tuple[str, str]:
    """入口局面の JSON とデッキ YAML を data/loops/entry/auto・data/decks/auto に書き、(入口のパス, デッキのパス) を相対で返す。
    盤面に置いた札以外は、デッキ（既定は中核の札 4 枚ずつ＋基盤の穴埋め）から配る。minimal は置いた札だけ（勝ち手段は含めない）。"""
    ids = [c["id"] for c in core]
    deck = list(deck) if deck is not None else X.deck_of(rules, ids)
    spec = X.entry_spec(rules, deck, [], mana, 1, {})
    p0 = spec["p0"]

    def take(cid):
        for z in ("deck", "hand", "shield", "mana"):
            if cid in p0[z]:
                p0[z].remove(cid)
                return
        raise ValueError(f"{id}: {cid} がデッキの枚数を超える")
    for z, cards in (("bz", bz), ("graveyard", graveyard), ("hand", hand)):
        for c in cards:
            take(c)
    p0["bz"], p0["graveyard"] = list(bz), list(graveyard)
    p0["hand"] = list(hand) + p0["hand"]
    for z, n in (("hand", 5), ("shield", 5), ("mana", mana)):
        while len(p0[z]) < n:
            p0[z].append(p0["deck"].pop())
        del p0[z][n:]
    placed = {"bz": list(bz), "graveyard": list(graveyard), "hand": list(hand)}
    minimal = [{"match": {"name": i}, "n": ids_n, "op": ">=", "owner": 0, "zone": z, "zones": []}
               for z, cs in placed.items() for i, ids_n in sorted({c: cs.count(c) for c in cs}.items())]
    entry = {"name": f"{name}（入口）", "kind": "deterministic", "deck_floor": 1, "delta": {}, "goal": [], "limit": None,
             "hazards": ["field_removal", "counter"], "routes": [], "minimal": minimal,
             "source": {"board": {"opp_deck": spec["deck_left"][1], "opp_deck_total": spec["deck_size"],
                                  "p0": {z: p0[z] for z in ("bz", "graveyard", "hand", "mana", "shield")}, "p1": spec["p1"]},
                        "budget": budget, "deck": f"data/decks/auto/{id}.yaml",
                        "core": [{"any": [{c["id"]: int(c.get("copies", 1))}], "role": c.get("role", "部品"), "part": c.get("part", "loop")} for c in core],
                        "note": note}}
    ep, dp = root / "data" / "loops" / "entry" / "auto" / f"{id}.json", root / "data" / "decks" / "auto" / f"{id}.yaml"
    ep.parent.mkdir(parents=True, exist_ok=True)
    dp.parent.mkdir(parents=True, exist_ok=True)
    ep.write_text(json.dumps(entry, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    dp.write_text(yaml.safe_dump({"deck": deck}, allow_unicode=True), encoding="utf-8")
    return str(ep.relative_to(root)), str(dp.relative_to(root))


def make_candidate(rules, *, id: str, name: str, core: list[dict], entry: str, win: str = "effect", split: str = "discovered",
                   types=("loop",), procedure=(), note: str = "", seeds=range(1, 9), max_turn: int = 2, budget: int = 1500,
                   certificate: dict | None = None, route_stages=None, cert_of: str | None = None) -> registry.Candidate:
    """候補の組み立て（核の札の名前の補完・各欄）はここだけ。submit_entry、盤面から作る submit_board、部品探索（hunt_pipeline）、
    取り込み（intake、検証を並列にするため組み立てと登録を分ける）がここを通る。"""
    return registry.Candidate(
        id=id, name=name, split=split, types=list(types), win=win, entry=entry, procedure=list(procedure), seeds=list(seeds),
        max_turn=max_turn, budget=budget, note=note, certificate=certificate, route_stages=route_stages, cert_of=cert_of,
        core=[{"id": c["id"], "name": rules.cards[c["id"]].name, "role": c.get("role", "部品"), "part": c.get("part", "loop")} for c in core])


def submit_entry(rules, *, purpose: str = "eval", path=registry.PATH, **kw):
    """作り済みの入口局面（entry = リポジトリ相対のパス）から候補を作って検証に流す。(Evidence, 登録簿の行) を返す。"""
    from ..eval.verify import register
    return register(rules, make_candidate(rules, **kw), purpose=purpose, path=path)


def submit_board(rules, *, id: str, name: str, core: list[dict], bz=(), graveyard=(), hand=(), mana: int = 5, win: str = "effect",
                 split: str = "discovered", types=("loop",), procedure=(), note: str = "", seeds=range(1, 9), max_turn: int = 2,
                 budget: int = 1500, deck: list[str] | None = None, certificate: dict | None = None, purpose: str = "eval", path=registry.PATH, root: Path = REPO, cert_of: str | None = None):
    """中核（[{id, role, part, copies}]）と入口の盤面から候補を作って検証に流す。(Evidence, 登録簿の行) を返す。"""
    entry, deck_path = build_entry(rules, id=id, name=name, core=core, bz=bz, graveyard=graveyard, hand=hand, mana=mana,
                                   budget=budget, note=note, deck=deck, root=root)
    route = auto_route(rules, id=id, entry=entry, deck_path=deck_path, root=root)
    return submit_entry(rules, id=id, name=name, core=core, entry=entry, win=win, split=split, types=types, procedure=procedure,
                        note=note, seeds=seeds, max_turn=max_turn, budget=budget, certificate=certificate, purpose=purpose, path=path,
                        route_stages=route, cert_of=cert_of)


def auto_route(rules, *, id: str, entry: str, deck_path: str, root: Path = REPO) -> str | None:
    """入口の最小盤面Mとデッキの札から、大局観が読む経路の段を自動で作り data/loops/route/<id>_chain.yaml に書く（2026-12-02）。
    中核どうしの連鎖（札Aの効果が札Bを出す・墓地へ置く）を逆にたどる（entryroute.route_from_chains）。
    入口の段しか作れなければ書かずに None（経路の段なし＝従来どおり）。"""
    from . import entryroute as ER
    ls = json.loads((root / entry).read_text(encoding="utf-8"))
    deck = (yaml.safe_load((root / deck_path).read_text(encoding="utf-8")) or {}).get("deck") or []
    pool = sorted({c for c in deck if c in rules.cards})
    out = ER.route_from_chains(rules, ls.get("minimal") or [], pool, Path(entry).relative_to("data/loops/entry").with_suffix("").as_posix())
    if len(out["stages"]) <= 1:
        return None
    out["name"] = f"{id}_chain"
    rp = root / "data" / "loops" / "route" / f"{id}_chain.yaml"
    rp.parent.mkdir(parents=True, exist_ok=True)
    rp.write_text("# discovery/submit.auto_route で自動生成（entryroute.route_from_chains）\n" +
                  yaml.safe_dump(out, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return f"{id}_chain"
