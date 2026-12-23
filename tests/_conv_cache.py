"""テスト用: 変換データ（converted）の読み込みを1プロセス1回にする（ファイルの更新時刻・大きさが変われば読み直す）。
find / all_cards が返すのは毎回その札の深いコピーなので、テストが書き換えても他のテストに漏れない。
full_rules / cached_rules が返す Rules はプロセス内で共有する読み取り専用の物で、書き換えてはいけない
（定義だけで決まる派生キャッシュが Rules に付くのは想定済み。書き換えたいテストは load_rules() の写しを使う）。"""
import copy
import os
import sys
from pathlib import Path

from dmsim.cards import cardstore

# `from _conv_cache import` と `from tests._conv_cache import` で別モジュールとして
# 読み込まれるとキャッシュが二重になるため、両方の名前を同じモジュールに寄せる。
sys.modules.setdefault("_conv_cache", sys.modules[__name__])
sys.modules.setdefault("tests._conv_cache", sys.modules[__name__])

_cache: dict = {}


def _sig(path: Path):
    path = Path(path)
    files = sorted(path.glob("*.yaml")) if path.is_dir() else [path]
    return tuple((str(f.resolve()), f.stat().st_mtime_ns, f.stat().st_size) for f in files if f.exists())


def _entry(path):
    # 相対パスと絶対パスで同じファイルを二度パースしないよう正規化する
    key = str(Path(path).resolve())
    sig = _sig(path)
    ent = _cache.get(key)
    if ent is None or ent[0] != sig:
        cards = cardstore.read(path) if sig else []
        ent = _cache[key] = (sig, {c["id"]: c for c in cards}, cards)
    return ent


def find(path, cid):
    """path の変換データから id が cid の札（深いコピー）。無ければ None。"""
    c = _entry(path)[1].get(cid)
    return copy.deepcopy(c) if c is not None else None


def all_cards(path):
    """path の変換データ全件（深いコピーのリスト）。パースは1プロセス1回。"""
    return copy.deepcopy(_entry(path)[2])


PROTO = Path(__file__).parent.parent / "data" / "cards" / "proto.yaml"


def proto_card(cid):
    """proto.yaml から id が cid の札（深いコピー）。読み込みは1プロセス1回。

    各 pilot テストが自前の _proto_card で proto.yaml を毎回 safe_load し直す
    のを避けるための共有入口。"""
    return find(str(PROTO), cid)


_DATA = Path(__file__).parent.parent / "data"
_rules_cache: dict = {}


def _rules_key():
    """Rules の中身を決める入力の署名。カード定義とルールテーブルの更新時刻・大きさと、
    読み方を変える環境変数（converted を除くか、承認済みだけか）で分ける。"""
    from dmsim.cards.cardfiles import card_files
    files = card_files() + sorted((_DATA / "rules").glob("*.yaml"))
    sig = tuple((str(f), f.stat().st_mtime_ns, f.stat().st_size) for f in files if f.exists())
    return (bool(os.environ.get("DMSIM_SKIP_CONVERTED")),
            bool(os.environ.get("DMSIM_ONLY_APPROVED")), sig)


def cached_rules():
    """今の環境変数での Rules を1プロセス1回だけ構築して使い回す（読み取り専用・共有）。

    load_rules() 自体も構築結果を pickle で保持するが、呼ぶたびに写しを作り直す
    （converted 込みで約0.4秒）。モジュールごとに呼ぶテストが数百あるため、
    ここでは同じ物を返す。書き換えるテストは load_rules() を直接使うこと。"""
    from dmsim.base.workspace import load_rules
    key = _rules_key()
    rules = _rules_cache.get(key)
    if rules is None:
        rules = _rules_cache[key] = load_rules()
    return rules


def full_rules():
    """converted.yaml 込みの Rules（共有・読み取り専用）。conftest と他モジュールの setdefault が収集後に
    DMSIM_SKIP_CONVERTED=1 を戻すため、import 時の pop だけでは全体実行で効かない。読む間だけ外して戻す。"""
    old = os.environ.pop("DMSIM_SKIP_CONVERTED", None)
    try:
        return cached_rules()
    finally:
        if old is not None:
            os.environ["DMSIM_SKIP_CONVERTED"] = old
