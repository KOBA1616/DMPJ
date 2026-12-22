#!/usr/bin/env python3
"""Kaggle で速さを測る・自己対戦を回すための一式を1フォルダと zip にまとめる（Kaggle へは送らない）。

  maturin build --release -o dist/wheel --manifest-path rust/dmcore/Cargo.toml
  python tools/kaggle_pack.py --wheel dist/wheel/dmcore-*.whl -o dist/dmpj-kaggle

中身: dmcore のホイール、ルール一式、カードの通し番号、測定対象の3デッキ、bench.py。
これを Kaggle の「非公開」データセットとして上げ、ノートブックの入力に付ける。
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wheel", required=True)
    ap.add_argument("-o", "--out", default="dist/dmpj-kaggle")
    a = ap.parse_args()
    import yaml
    from dmsim.ai.encode import Vocab
    from dmsim.base.workspace import load_rules
    from dmsim.engine import rustcore
    from tools.bench_2p import load_deck

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rules = load_rules()
    (out / "rules_bundle.json").write_text(rustcore._bundle_json(rules), encoding="utf-8")
    (out / "vocab.json").write_text(json.dumps(list(Vocab(rules).ids)), encoding="utf-8")
    decks = {}
    for name in target_decks(yaml.safe_load((ROOT / "configs/target_decks.yaml").read_text(encoding="utf-8"))):
        deck = load_deck(str(ROOT / f"data/decks/{name}.yaml"))
        spec = rustcore.new_game_spec(rules, [], 0, 0)
        del spec["decks"]
        spec["multi_civ"] = {c: spec["multi_civ"][c] for c in sorted(set(deck))}   # 使う札の分だけにする（局ごとの読み込みを軽く）
        decks[name] = {**spec, "deck": deck}
    (out / "decks.json").write_text(json.dumps(decks, ensure_ascii=False), encoding="utf-8")
    shutil.copy(a.wheel, out)
    shutil.copy(ROOT / "tools/kaggle_bench/bench.py", out)
    z = shutil.make_archive(str(out), "zip", out)
    print(z, f"{Path(z).stat().st_size / 1e6:.1f} MB", sorted(p.name for p in out.iterdir()))


def target_decks(cfg) -> list[str]:
    d = cfg["decks"] if isinstance(cfg, dict) and "decks" in cfg else cfg
    names = [x if isinstance(x, str) else x.get("name") or x.get("path") or x.get("deck") for x in (d.values() if isinstance(d, dict) else d)]
    return [Path(n).stem for n in names]


if __name__ == "__main__":
    main()
