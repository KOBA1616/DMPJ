"""探索・プレイの公開口 S3（search/ 内部モジュールの再公開）。

S4 以上（評価・発見・自動改善・デッキ構築・tools）は search の内部モジュールを直接 import せず、ここから import する。
名前はここに足したものだけが公開。内部の整理（ファイル分割・改名）はここの再公開を保てば上層に波及しない。
手の探索そのものは dmsim.play_api（play / play_turns / search_turn）を使う。ここは型・方策・評価重み・ツール関数の置き場。
"""
from __future__ import annotations

# モジュールそのもの（名前空間として使うもの）
from . import access, bestfirst, compose, cycles, defense, game, lapplan, loop_first, macro, resolution, roles, route_goal, turn  # noqa: F401

# 名前の再公開
from .bestfirst import Weights, beam, priority  # noqa: F401
from .fair import FairTurnSearch  # noqa: F401
from .game import GameResult, fair_game, finish_result, origin, play_game, record_turn_loops, run_turns, set_default_lock_judge  # noqa: F401
from .leaf_eval import WIN, Weights, evaluate  # noqa: F401
from .leaf_parts import ID_ALIAS, Part, PartsSpec, default_board, default_need, heavy_ids, load_specs, make_value_fn, parts_id_for_decks  # noqa: F401
from .loop_first import discover_loops  # noqa: F401
from .opponent import OppModel, PRESETS, RESIST_CONTROL, RESIST_TRIGGERS, resistance  # noqa: F401
from .origins import auto_origins, origin_key  # noqa: F401
from .prep import with_prep_bonus  # noqa: F401
from .abreach import fair_reach, reach_target_ab  # noqa: F401
from .reachsearch import board_met, fraction, reach_chain, reach_rate, reach_target, zone_counts  # noqa: F401
from .route_goal import drawout_on  # noqa: F401
from .turn import Detectors, TurnSearch, charge_only_policy, greedy_policy, is_burn_loop, is_engine_loop, own_turn, set_beam_prior_weight, set_default_order_fn  # noqa: F401


def set_route_want(f):
    """メインフェイズの手の並びで先頭にする札の定義ID集合を返す関数 f(eng, player) を差し替え、古い関数を返す（None で既定）。"""
    from . import turn as _t
    old, _t.ROUTE_WANT = _t.ROUTE_WANT, f
    return old


def set_avoid_play(f):
    """メインフェイズで場に出す手を後回しにする札の定義ID集合を返す関数 f(eng, player) を差し替え、古い関数を返す（None で既定）。"""
    from . import turn as _t
    old, _t.AVOID_PLAY = _t.AVOID_PLAY, f
    return old


def determinized_copy(eng, me: int = 0, seed: int = 0):
    """eng の複製で、me から見えない札（自分の山札・盾、相手の手札など）を観測と矛盾しない並びに入れ替えたもの（公平な下調べ用）。"""
    from ..engine.view import inject_state, state_of
    from .infoset import determinize
    e = eng.clone()
    inject_state(e, determinize(state_of(eng), me, seed))
    return e
