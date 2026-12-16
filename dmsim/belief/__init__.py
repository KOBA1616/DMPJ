"""信念（S3）: 見えない札の分布。docs/hidden-info-design.md の E2〜E4 の置き場。

search から使われる側で、dmsim.search を import しない（tests/test_layers.py で固定）。
段階1では E3 の Pool（持ち主ごとの残り札の分布）と、それを使う決定化だけを持つ。"""
from .pool import HIDDEN_ZONES, Pool, determinize, hidden_cids, known_from_pub, pools

__all__ = ["HIDDEN_ZONES", "Pool", "determinize", "hidden_cids", "known_from_pub", "pools"]
