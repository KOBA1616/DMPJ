# conftest の規約: environ.pop("DMSIM_SKIP_CONVERTED" を含むテストは、確認前の変換結果も読み込む（サガ系の札が必要）
from dmsim.base.workspace import load_rules
from dmsim.base import registry as R
from dmsim.base.loopspec import LoopSpec
from dmsim.discovery import pipeline as P


def test_drop_win_on_field_moves_saga_finisher_to_hand():
    rules = load_rules()
    row = R.get("saga_user_v1_cert")
    ls = LoopSpec.from_json(open(row["entry"], encoding="utf-8").read())
    b = ls.source["board"]["p0"]
    board = {z: list(b[z]) for z in ("bz", "graveyard", "hand")}
    core = [dict(c, part="win") if c["id"] == "dmrp03-s03" else c for c in row["core"]]
    out = P._drop_win_on_field(rules, ls, board, core, row["certificate"]["origin"], row["certificate"]["moves"][0])
    assert "dmrp03-s03" not in out["bz"] and "dmrp03-s03" in out["hand"]
