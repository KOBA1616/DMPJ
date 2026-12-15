"""候補の型 CandidateSpec（S5）。run_candidate に渡す候補を、キーの決まった不変の型にする。

これまでの候補は暗黙のキーの dict で、綴りの間違いが黙って無視された。ここで受けるキーを決め、知らないキーは ValueError にする。
dict 互換（get / [] / in / to_dict）を残してあり、従来の dict をそのまま渡せる。get の既定値は「渡されなかったキー」にだけ効く
（キーごとに呼び出し側の既定が違う箇所があるため、型に既定値は持たせない）。
"""
from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import Any

from ..base.api_version import API_VERSION  # noqa: E402,F401

_KEYS = ("id", "name", "core", "bz", "graveyard", "hand", "mana", "note", "origin", "fold_gy", "max_origins",
         "cycle", "cycle_budgets", "cycle_rounds", "wins", "deck", "cert_of")


@dataclass(frozen=True)
class CandidateSpec:
    """候補。id と core だけ必須。盤面(bz・graveyard・hand)・mana・起点(origin)・畳み(fold_gy)・周の目録(cycle*)・勝ち手段(wins)は任意。"""
    id: str
    core: tuple
    name: str | None = None
    bz: tuple = ()
    graveyard: tuple = ()
    hand: tuple = ()
    mana: int | None = None
    note: str | None = None
    origin: Any = None
    fold_gy: Any = None
    max_origins: int | None = None
    cycle: Any = None
    cycle_budgets: tuple | None = None
    cycle_rounds: int | None = None
    wins: int | None = None
    deck: Any = None
    cert_of: str | None = None   # 証明書だけを足す行が指す元の id（certgap が付ける）
    _given: frozenset = field(default=frozenset(), repr=False, compare=False)
    version: int = API_VERSION

    @classmethod
    def from_dict(cls, d: dict) -> "CandidateSpec":
        bad = sorted(set(d) - set(_KEYS))
        if bad:
            raise ValueError(f"候補に未知のキー: {bad}（使えるキー: {list(_KEYS)}）")
        if "id" not in d or "core" not in d:
            raise ValueError("候補には id と core が要る")
        kw = {k: d[k] for k in d}
        for k in ("core", "bz", "graveyard", "hand"):
            if k in kw and kw[k] is not None:
                kw[k] = tuple(kw[k])
        return cls(**kw, _given=frozenset(d))

    @classmethod
    def coerce(cls, x) -> "CandidateSpec":
        return x if isinstance(x, cls) else cls.from_dict(dict(x))

    # ---- dict 互換 ----
    def get(self, k: str, default=None):
        return getattr(self, k) if k in self._given else default

    def __getitem__(self, k: str):
        if k not in self._given:
            raise KeyError(k)
        return getattr(self, k)

    def __contains__(self, k) -> bool:
        return k in self._given

    def to_dict(self) -> dict:
        return {k: (list(v) if isinstance(v, tuple) else v) for k in _KEYS if k in self._given for v in [getattr(self, k)]}
