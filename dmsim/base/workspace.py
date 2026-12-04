"""ルール読み込みの窓口 load_rules と、ワーカーごとの共有物 Workspace（S0）。

- load_rules(card_files, only_approved): 定義元は cards/defs.py（S1）。S0 から S1 を静的に import すると層が逆流するので、
  呼ぶ時に importlib で解決する。呼び出し側は全層から `from dmsim.base.workspace import load_rules` だけを使う。
  引数・キャッシュ（mtime 署名の deepcopy）・only_approved の扱いは defs.load_rules と同じ。
- Workspace: プロセスごとの共有物（読み込み済みルールなど）。dict のように W["rules"] でも読み書きでき、
  W.rules / W.init(cards_paths) も使える。eval/measure.W はこの1個（子プロセスは fork で親の中身を引き継ぐ）。
"""
from __future__ import annotations

import importlib


def load_rules(card_files=None, only_approved=None):
    return importlib.import_module("dmsim.cards.defs").load_rules(card_files, only_approved)


class Workspace(dict):
    @property
    def rules(self):
        return self["rules"]

    @rules.setter
    def rules(self, value):
        self["rules"] = value

    def init(self, cards_paths=None, only_approved=None):
        """ルールを読み込んで保持する（ワーカー初期化用）。"""
        self["rules"] = load_rules(cards_paths, only_approved)
        return self["rules"]
