"""対戦ログの監視役: 登録簿に無い勝ち（ループ・山札切れ・ロックなど）を候補に起こして run_candidate へ回す（2026-12-02）。

札の ID は書かない。自己対戦・大量対戦のどの対局にも手で呼んで使える部品で、定期実行には組み込まない。
  w = GameWatcher()
  res = play_watched(rules, eng, [pol0, pol1], w)       # 1局を進めながら各ターン頭の盤面を記録する
  reps = watch_game(rules, w, res)                      # 勝者側の盤面から候補を起こし、未登録なら run_candidate へ
手順: ①局を観測（GameWatcher）→ ②勝ちが殴り(direct_attack)だけで資源の変化も無ければ除く（classify_win / classify_total）
→ ③勝者の盤面（場・墓地・手札・マナ数）を候補にする → ④登録簿の中核がすべて盤面に揃っていれば既知として除く
→ ⑤同じ盤面は一度だけ → ⑥run_candidate（段1の証明書→submit_entry→verify.register は中で行う）。
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from ..base import registry
from ..search.api import cycles as CY
from .auto import classify_win


def snapshot(eng, p: int) -> dict:
    """プレイヤー p の盤面（札の ID の列と、全ゾーンの枚数ベクトル）。"""
    s = eng.s
    z = lambda name: sorted(s.cards[c].defn for c in eng.zlist(name, p))
    bz = sorted(s.cards[c].defn for c in eng.bz_tops() if s.cards[c].controller == p)
    names, vec = CY.full_vector(eng, p)
    return {"turn": s.turn, "bz": bz, "graveyard": z("graveyard"), "hand": z("hand"), "mana": len(eng.zlist("mana", p)),
            "names": names, "vec": vec}


class GameWatcher:
    """1局の観測。決定点ごとに observe を呼ぶと、各ターンの最初の決定点で両者の盤面を記録する。"""

    def __init__(self):
        self.snaps: dict[int, list[dict]] = {0: [], 1: []}
        self._turn = None

    def observe(self, eng) -> None:
        t = eng.s.turn
        if t == self._turn:
            return
        self._turn = t
        for p in (0, 1):
            self.snaps[p].append(snapshot(eng, p))


def play_watched(rules, eng, policies, watcher: GameWatcher, max_decisions: int = 20000) -> dict | None:
    """policies[player](eng, d) -> 選択の添字リスト。終局まで進め、結果（winner, reason, turn…）を返す。"""
    for _ in range(max_decisions):
        d = eng.advance()
        if d is None:
            break
        watcher.observe(eng)
        eng.answer(list(policies[d["player"]](eng, d)))
    return eng.s.result


def signals(snaps: list[dict]) -> list[str]:
    """連続する自分のターン頭の盤面の差から、資源の変化の分類（classify_total）を集める。"""
    out: list[str] = []
    for a, b in zip(snaps, snaps[1:]):
        d = tuple(y - x for x, y in zip(a["vec"], b["vec"]))
        out += [k for k in CY.classify_total(a["names"], d)["kinds"] if k not in out]
    return out


def is_known(board: dict, *, path: Path = registry.PATH) -> str | None:
    """登録簿のどれかの中核が盤面（場・手札・墓地）にすべて揃っていれば、その id。"""
    have = set(board["bz"]) | set(board["hand"]) | set(board["graveyard"])
    for r in registry.load(path)["entries"]:
        core = {c["id"] for c in r["core"] if c.get("id")}
        if core and core <= have:
            return r["id"]
    return None


def board_sig(board: dict) -> str:
    key = json.dumps([board["bz"], board["graveyard"], board["hand"], board["mana"]], ensure_ascii=False)
    return hashlib.blake2b(key.encode(), digest_size=6).hexdigest()


def candidates_from_game(watcher: GameWatcher, result: dict | None, *, tail: int = 3, path: Path = registry.PATH,
                         seen: set | None = None) -> dict:
    """勝者の盤面から候補を起こす。戻り: {candidates, skipped: [{why,…}], signals}。"""
    out = {"candidates": [], "skipped": [], "signals": []}
    if not result or result.get("winner") is None:
        out["skipped"].append({"why": "no_winner"})
        return out
    w = result["winner"]
    snaps = watcher.snaps[w]
    out["signals"] = signals(snaps)
    if classify_win(result.get("reason")) == "plain" and result.get("reason") == "direct_attack" and not out["signals"]:
        out["skipped"].append({"why": "plain_beat"})
        return out
    seen = set() if seen is None else seen
    for b in reversed(snaps[-tail:]):
        if not b["bz"]:
            out["skipped"].append({"why": "empty_board", "turn": b["turn"]})
            continue
        sig = board_sig(b)
        if sig in seen:
            out["skipped"].append({"why": "seen", "sig": sig})
            continue
        known = is_known(b, path=path)
        if known:
            out["skipped"].append({"why": "registered", "id": known, "turn": b["turn"]})
            break   # これより前のターンも同じ札が揃っているので試さない
        seen.add(sig)
        out["candidates"].append({"id": f"lw-{sig}", "name": f"対戦ログ {sig}", "core": [{"id": c} for c in sorted(set(b["bz"]))],
                                  "bz": b["bz"], "graveyard": b["graveyard"], "hand": b["hand"], "mana": b["mana"],
                                  "note": f"対戦ログ監視: 勝ち={result.get('reason')} turn={b['turn']} 資源変化={','.join(out['signals']) or '-'}"})
    return out


def watch_game(rules, watcher: GameWatcher, result: dict | None, *, run=None, tail: int = 3, path: Path = registry.PATH,
               seen: set | None = None, **run_kw) -> dict:
    """候補を run_candidate に回す。run は差し替え可（既定は discovery.pipeline.run_candidate）。戻り: {reports, skipped, signals}。"""
    if run is None:
        from .pipeline import run_candidate as run
    c = candidates_from_game(watcher, result, tail=tail, path=path, seen=seen)
    reps = [run(rules, cand, path=path, **run_kw) for cand in c["candidates"]]
    return {"reports": reps, "skipped": c["skipped"], "signals": c["signals"], "stages": Counter(r["stage"] for r in reps)}
