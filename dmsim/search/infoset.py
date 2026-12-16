"""観測と決定化（旧名）。定義の正本は dmsim.belief.pool（Pool = 残り札の分布、docs/hidden-info-design.md の E3）。

ここは互換のための再公開だけ。新しいコードは dmsim.belief から import する。"""
from __future__ import annotations

from ..belief.pool import HIDDEN_ZONES, determinize, hidden_cids, known_from_pub  # noqa: F401
