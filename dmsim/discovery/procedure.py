"""登録前の候補で手順実行器を動かす（S5、2026-12-05）。

run_candidate の自動証明書（rep["certificate"]）をそのまま executor.measure_procedure に渡し、M 到達後を
「手順どおりに実行して何割勝てるか」で測る。登録簿にも data/loops/entry/auto にも書かない（一時フォルダに入口を作る）。
  rep = measure_candidate(rules, cand, range(1, 25))   # rep["procedure"] が measure_procedure の結果
"""
from __future__ import annotations

import tempfile
from unittest import mock
from pathlib import Path

from ..base import registry
from ..base.loopspec import LoopSpec
from ..cards import decks
from ..eval import executor as X
from ..eval import loop_entry as LE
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


def adapt_entry_to_deck(ls: LoopSpec, deck: list[str]) -> LoopSpec:
    """入口の盤面（自分の各ゾーン）の札のうち、デッキの枚数を超える札（デッキに無い穴埋め札）を、デッキに残っている非中核の札で代用した入口を返す。
    中核の札は変えない。代用で足りない時は ValueError。デッキは deck_list に載せる（指定デッキで M からの手順実行を測る近似）。"""
    from collections import Counter
    from dataclasses import replace
    core = set(LE.core_ids(ls))
    b = {**ls.source["board"], "p0": {z: list(ids) for z, ids in ls.source["board"]["p0"].items()}}
    have, used = Counter(deck), Counter()
    for ids in b["p0"].values():
        used.update(ids)
    spare = [c for c, n in (have - used).items() if c not in core for _ in range(n)]
    for z, ids in b["p0"].items():
        for i, c in enumerate(ids):
            if used[c] > have[c] and c not in core:
                if not spare:
                    raise ValueError("代用できる非中核札が足りない")
                used[c] -= 1
                ids[i] = spare.pop(0)
    return replace(ls, source=dict(ls.source, board=b, deck_list=list(deck)))


def LE_deck(ls: LoopSpec) -> list[str]:
    from ..eval import ruler_control as rc
    return list(rc._deck(ls))


def tutors_for(rules, ls: LoopSpec, deck: list[str] | None = None) -> dict:
    """{中核の札: [デッキの中でそれを探せる札（tutor）]}。entryroute.enablers の効果データから引く（札名の決め打ちなし）。無ければ空。"""
    from . import entryroute as ER
    core = list(LE.core_ids(ls))
    en = ER.enablers(rules, sorted(set(deck or LE_deck(ls))), core)
    return {c: v["tutor"] for c, v in en.items() if v.get("tutor")}


def measure_candidate(rules, cand, seeds, *, run_kw: dict | None = None, certificate: dict | None = None, entry_ls=None, reuse: bool = True, deck: list | None = None, **measure_kw) -> dict:
    """候補 → 証明書（run_candidate、登録なし）→ 手順実行の成功率。戻り: run_candidate の rep に "procedure" を足したもの。
    証明書が無ければ procedure は None。certificate（と entry_ls）を渡すか、登録簿に同じ id の証明書（moves あり）があれば、run_candidate を回さず再利用する（stage="reused"）。reuse=False で常に探索し直す。measure_kw は measure_procedure へ（max_turn, opp_level, fallback, n_scripts など）。"""
    row = None
    if reuse:   # 登録済みの行、無ければ棄却側（段1は成立して段2で棄却された行も手順は有効）。登録簿の判定は変えない
        for cid in (cand["id"], cand["id"] + "_cert"):   # certgap が作った証明書は <id>_cert の行にある
            row = registry.get(cid) or next((r for r in registry.load()["rejected"] if r.get("id") == cid), None)
            if row and (row.get("certificate") or {}).get("moves"):
                break
    cert = certificate or ((row or {}).get("certificate") or None)
    if cert and cert.get("moves"):
        # 既存の証明書（引数、または登録簿の同じ id の行）があれば探索を飛ばし、その入口と証明書で手順実行だけ測る
        name = registry.entry_name(row) if row else None
        ls = entry_ls or (LE.load(name) if name else None)
        if ls is not None:
            if deck is not None:   # 指定デッキに無い穴埋め札を非中核札で代用して測る
                ls = adapt_entry_to_deck(ls, deck)
            measure_kw.setdefault("tutors", tutors_for(rules, ls, deck) or None)
            proc = X.measure_procedure(rules, cand["id"], seeds, cert=cert, entry_ls=ls, **measure_kw)
            return {"id": cand["id"], "stage": "reused", "certificate": cert, "procedure": proc}
    with tempfile.TemporaryDirectory() as td, mock.patch.object(decks, "REPO", Path(td)):   # 相対のデッキパスは一時フォルダ側から読む
        root = Path(td)
        rep = P.run_candidate(rules, cand, submit=False, root=root, **(run_kw or {}))
        cert = rep.get("certificate")
        if not cert or not cert.get("moves"):
            return {**rep, "procedure": None}
        ls = entry_for_certificate(rules, P.CandidateSpec.coerce(cand), cert, root)
        measure_kw.setdefault("tutors", tutors_for(rules, ls, deck) or None)
        proc = X.measure_procedure(rules, cand["id"], seeds, cert=cert, entry_ls=ls, **measure_kw)
    return {**rep, "procedure": proc}
