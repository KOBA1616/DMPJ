"""証明書のない入口に手順データ（自動の証明書 moves）を作る（S5、2026-12-05）。

登録簿の全行を走査し（audit）、段1の証明書が無い・moves が空の入口について run_candidate で証明書を自動で作る（fill）。
- 作った証明書は run_candidate(submit=True) → verify.register の正規の流れで「<元id>_cert」として登録する（元の行は書き換えない）。
- 予算で区切る: 1回の fill は seconds 秒まで、1件ごとに別プロセスで item_seconds 秒の上限（超えたら打ち切り）。
  結果は data/discovery/certgap_state.json に1件ごと保存し、done は飛ばして再開できる（フォアグラウンド10分以内の単位）。
札の名前は持たない。入口の最小部品（minimal の名前指定）と中核は登録簿の行から取る。
"""
from __future__ import annotations

import json
import multiprocessing as mp
import time
from pathlib import Path

from ..base import registry
from ..base.loopspec import LoopSpec

REPO = Path(__file__).resolve().parents[2]
STATE = REPO / "data" / "discovery" / "certgap_state.json"
SUFFIX = registry.CERT_SUFFIX
LOOP_TYPES = {"loop"}


def audit(path=None) -> list[dict]:
    """登録簿の全行の証明書の有無。status: ok / no_cert / empty_moves / no_entry / not_loop。"""
    reg = registry.load(path) if path else registry.load()
    out = []
    for kind in ("entries", "rejected"):
        for r in reg[kind]:
            cert = r.get("certificate") or None
            moves = (cert or {}).get("moves") or []
            if not set(r.get("types") or []) & LOOP_TYPES:
                st = "not_loop"
            elif not r.get("entry"):
                st = "no_entry"
            elif not cert:
                st = "no_cert"
            elif not moves:
                st = "empty_moves"
            else:
                st = "ok"
            out.append({"id": r["id"], "kind": kind, "entry": r.get("entry"), "status": st, "n_moves": len(moves), "failed_at": r.get("failed_at")})
    return out


def covered(rows: list[dict]) -> set[str]:
    """すでに「<id>_cert」の行が証明書つきである元 id。"""
    ok = {r["id"] for r in rows if r["status"] == "ok"}
    return {registry.cert_of(r) for r in rows if registry.cert_of(r) and r["id"] in ok}


def gaps(rows: list[dict]) -> list[dict]:
    done = covered(rows)
    return [r for r in rows if r["status"] in ("no_cert", "empty_moves") and r["id"] not in done and not r["id"].endswith(SUFFIX)]


DECK_PATTERNS = ("*_user[0-9]*",)   # ユーザー指定のデッキ（穴埋め・基盤づくり等は対象外）


def deck_gaps(rows: list[dict], root: Path = REPO / "data" / "decks", patterns=DECK_PATTERNS) -> list[dict]:
    """data/decks の yaml に combos: [登録簿のid] と書かれたデッキのうち、<デッキ名>_cert がまだ証明書つきでないもの（指定デッキ用の入口）。"""
    import yaml
    done = {r["id"] for r in rows if r["status"] == "ok"}
    out = []
    for p in sorted(x for pat in patterns for x in root.glob(pat + ".yaml")):
        d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        if isinstance(d, dict) and d.get("deck") and d.get("combos") and p.stem + SUFFIX not in done:
            out.append({"id": p.stem, "combo": d["combos"][0], "deck": list(d["deck"])})
    return out


def candidate_for(row: dict, *, full_board: bool = False, deck_name: str | None = None, deck: list | None = None) -> dict:
    """登録簿の行の入口から run_candidate の候補を作る。盤面は minimal の名前指定の部品（full_board=True なら入口の p0 盤面そのまま）。"""
    ls = LoopSpec.from_json((REPO / row["entry"]).read_text(encoding="utf-8"))
    p0 = (ls.source.get("board") or {}).get("p0") or {}
    mana = len(p0.get("mana") or []) or 5
    board = {z: list(p0.get(z) or []) for z in ("bz", "graveyard", "hand")}
    if not full_board:
        board = {z: [] for z in board}
        for p in ls.minimal:
            nm = (p.match or {}).get("name")
            zs = [p.zone] if p.zone else list(p.zones or [])
            if nm and getattr(p, "owner", 0) == 0:
                for z in zs:
                    if z in board:
                        board[z] += [nm] * (getattr(p, "n", 1) or 1)
    core = [{"id": c["id"], "role": c.get("role", "部品"), "part": c.get("part", "loop"), "copies": 4} for c in row["core"]]
    have = {c["id"] for c in core}
    core += [{"id": i, "role": "盤面の札", "part": "loop", "copies": 4} for i in dict.fromkeys(x for z in board.values() for x in z) if i not in have]   # 盤面にある中核以外の札もデッキに入れる
    cand = {"id": (deck_name or row["id"]) + SUFFIX, "name": row.get("name", row["id"]) + (f"（{deck_name}）" if deck_name else "") + "（自動証明書）", "core": core, "mana": mana,
            "note": f"{row['id']} の入口から certgap が自動で証明書を作った" + (f"（デッキ {deck_name}）" if deck_name else ""), **board}
    if not deck_name:   # 指定デッキ用の行（<デッキ名>_cert）は元の行の「証明書の補い」ではないので cert_of を付けない
        cand["cert_of"] = row["id"]
    if deck:
        cand["deck"] = deck
    return cand


def mem_cap_mb(frac: float = 0.6) -> float | None:
    """このコンテナのメモリ上限(cgroup)の frac 倍(MB)。取れなければ None。探索は OOM で落ちる前にこの値で止まって途中結果を残す。"""
    for pth in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            v = Path(pth).read_text().strip()
            if v.isdigit() and int(v) < 1 << 50:
                return int(v) / 1048576 * frac
        except OSError:
            continue
    return None


def _work(cand: dict, q) -> None:
    import os
    cap = mem_cap_mb()
    if cap and "DMSIM_BF_MEM_MB" not in os.environ:
        os.environ["DMSIM_BF_MEM_MB"] = str(int(cap))
    from ..base.workspace import load_rules
    from . import pipeline as P
    rules = load_rules(only_approved=False)
    rep = P.run_candidate(rules, cand, submit=True)
    cert = rep.get("certificate") or {}
    q.put({"stage": rep.get("stage"), "moves": len(cert.get("moves") or []), "note": (rep.get("minimal") or {}).get("note"),
           "nodes_used": (rep.get("cycle") or {}).get("nodes_used"), "stopped": (rep.get("cycle") or {}).get("stopped")})   # 計画が立つまでに使った節点数（次回以降の予算の目安）


def _attempt(cand: dict, seconds: float) -> dict:
    ctx = mp.get_context("fork")
    q = ctx.Queue()
    p = ctx.Process(target=_work, args=(cand, q), daemon=True)
    t0 = time.time()
    p.start()
    p.join(seconds)
    if p.is_alive():
        p.kill()
        p.join()
        return {"status": "timeout", "seconds": round(time.time() - t0, 1)}
    try:
        r = q.get(timeout=2)
    except Exception:   # noqa: BLE001
        return {"status": "error", "seconds": round(time.time() - t0, 1)}
    return {"status": "done" if r["moves"] else "no_cert", "seconds": round(time.time() - t0, 1), **r}


def load_state(path: Path = STATE) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def fill(*, seconds: float = 540, item_seconds: float = 240, only: list[str] | None = None, state_path: Path = STATE, retry: bool = False,
         attempt=_attempt, long: bool = False) -> dict:
    """予算内で証明書のない入口を順に試す。done は飛ばす（retry=True で timeout/no_cert も再試行）。1件ごとに state へ保存。
    long=True は重い組の別枠: 短い枠で timeout した入口だけを、長い item_seconds で試す（日次の短い枠は timeout を飛ばすので、
    重い入口が短い枠を塞がない）。入口の名前は見ない。結果は同じ state に記録し、done になれば短い枠でも飛ばされる。"""
    state = load_state(state_path)
    rows = {r["id"]: r for kind in ("entries", "rejected") for r in registry.load()[kind]}
    aud = audit()
    todo = [g for g in gaps(aud) + [{**d, "deck_gap": True} for d in deck_gaps(aud) if d["combo"] in rows] if not only or g["id"] in only]
    t0 = time.time()
    for g in todo:
        prev = state.get(g["id"], {}).get("status")
        if prev == "done":
            continue
        if long:
            if prev != "timeout":
                continue
        elif prev in ("timeout", "no_cert", "error") and not retry:
            continue
        left = seconds - (time.time() - t0)
        if left < 20:
            break
        row, kw = (rows[g["combo"]], {"deck_name": g["id"], "deck": g["deck"]}) if g.get("deck_gap") else (rows[g["id"]], {})
        res = attempt(candidate_for(row, **kw), min(item_seconds, left))
        left = seconds - (time.time() - t0)
        if res["status"] == "no_cert" and left >= 20:   # 最小部品だけの盤面で証明書が出なければ、入口の盤面そのままで試す
            res = {**attempt(candidate_for(row, full_board=True, **kw), min(item_seconds, left)), "variant": "full_board"}
        state[g["id"]] = {**res, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "attempts": state.get(g["id"], {}).get("attempts", 0) + 1}
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return state
