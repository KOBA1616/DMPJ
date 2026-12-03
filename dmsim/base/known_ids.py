"""既知コンボの札ID・古いIDの読み替えを1か所に置く（search/leaf_parts と discovery/closedsets が別々に持っていた分）。S0 の定数だけで、上の層を import しない。"""
from __future__ import annotations

SAGA = "dm22ex2-021"
XENARCH = "dm22rp2x-004"
AKASHIC = "dm23ex2-009"
ORZEKIA = "dm23bd7-035"
WOKANNA = "dm24ex1-038"
HOLYEND = "dmrp12-s01"          # alias（正準は dm25sp1-003）
DRAGELION, SHAKOGAIRU, ET = "dm22ex1-007", "dmrp03-s03", "dm26ex2-071"

# known_combos 側の収録IDとエンジン登録IDが違う同一カード（読み替えないと部品として数えられない。例: アカシック3 が 0 枚扱い）
ID_ALIAS = {"dm23ex2-cho005": AKASHIC}   # 完全水中要塞 アカシック3（combos.yaml は 2026-11-13 に直した。古い記録の読み替え用）


def canon(i: str) -> str:
    return ID_ALIAS.get(i, i)
