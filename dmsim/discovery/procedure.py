"""登録前の候補で手順実行器を動かす（S5、2026-12-05）。

run_candidate の自動証明書（rep["certificate"]）をそのまま executor.measure_procedure に渡し、M 到達後を
「手順どおりに実行して何割勝てるか」で測る。登録簿にも data/loops/entry/auto にも書かない（一時フォルダに入口を作る）。
  rep = measure_candidate(rules, cand, range(1, 25))   # rep["procedure"] が measure_procedure の結果
"""
from __future__ import annotations

import tempfile
from unittest import mock
from pathlib import Path

from ..base.loopspec import LoopSpec
from ..cards import decks
from ..eval import executor as X
from . import pipeline as P
from . import submit as S


def entry_for_certificate(rules, cand, cert: dict, root: Path) -> LoopSpec:
    """証明書の M（縮約後の盤面）を入口にした LoopSpec。root に入口の JSON を書いて読み直す。"""
    m = cert["M"]
    entry, deck_path = S.build_entry(rules, id=cand["id"], name=cand.get("name", cand["id"]), core=list(cand["core"]), mana=cand.get("mana", 5),
                             deck=cand.get("deck"), root=root, bz=m.get("bz", []), graveyard=m.get("graveyard", []), hand=m.get("hand", []))
    ls = LoopSpec.from_json((root / entry).read_text(encoding="utf-8"))
    ls.source["deck"] = str(root / deck_path)   # デッキは一時フォルダにあるので絶対パスで指す（相対だと REPO 側を探す）
    return ls


def measure_candidate(rules, cand, seeds, *, run_kw: dict | None = None, **measure_kw) -> dict:
    """候補 → 証明書（run_candidate、登録なし）→ 手順実行の成功率。戻り: run_candidate の rep に "procedure" を足したもの。
    証明書が無ければ procedure は None。measure_kw は measure_procedure へ（max_turn, opp_level, fallback, n_scripts など）。"""
    with tempfile.TemporaryDirectory() as td, mock.patch.object(decks, "REPO", Path(td)):   # 相対のデッキパスは一時フォルダ側から読む
        root = Path(td)
        rep = P.run_candidate(rules, cand, submit=False, root=root, **(run_kw or {}))
        cert = rep.get("certificate")
        if not cert or not cert.get("moves"):
            return {**rep, "procedure": None}
        ls = entry_for_certificate(rules, P.CandidateSpec.coerce(cand), cert, root)
        proc = X.measure_procedure(rules, cand["id"], seeds, cert=cert, entry_ls=ls, **measure_kw)
    return {**rep, "procedure": proc}
