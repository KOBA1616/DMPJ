"""学習モデルの方策で探索の候補手を並べ替える口（案C: 方策の並べ替えの A/B 用）。

load_policy_model(path, rules) で npz を読み（AbAttnModel / Model / AttrModel を中身で判別）、
install_policy_order(model, vocab) で TurnSearch の既定の並べ替えに入れる。並べ替えだけで枝刈りはしない
（探索の完全性は保たれ、変わるのは予算内でどの枝を先に見るか）。uninstall_policy_order() で戻す。"""
from __future__ import annotations

import numpy as np

from ..search.api import set_beam_prior_weight, set_default_order_fn
from .demo import policy_order_fn
from .encode import Vocab


def load_policy_model(path: str, rules):
    """npz を読み (model, vocab) を返す。注意モデル（_block_names を持つ）は AbAttnModel で、他は load_any。"""
    vocab = Vocab(rules)
    z = np.load(path)
    if "_block_names" in z:
        from .model_abattn import AbAttnModel
        return AbAttnModel.load(path, vocab, rules=rules), vocab
    from .model_attr import load_any
    return load_any(path), vocab


def install_policy_order(model, vocab, cap: int | None = None, beam_prior: float = 0.0) -> None:
    """TurnSearch と M 到達のビーム(reach_target)の候補を方策順に並べる。beam_prior>0 でビームの点数に順位の罰則も足す。"""
    set_default_order_fn(policy_order_fn(model, vocab, cap=cap))
    set_beam_prior_weight(beam_prior)


def uninstall_policy_order() -> None:
    set_default_order_fn(None)
    set_beam_prior_weight(0.0)
