"""カードの埋め込み（dmsim/ai/card_embed.py）と組の順位づけ（dmsim/discovery/embed_rank.py）を使う窓口。

  python tools/card_embed.py build                          # 埋め込みを作る（札データが変わっていれば作り直す。.cache/card_embed/）
  python tools/card_embed.py similar dm22ex2-021            # 似た札
  python tools/card_embed.py search "墓地からクリーチャーを出す"   # 欲しい能力の説明に合う札
  python tools/card_embed.py partners dm22ex2-021 [--max-cost 5]   # 組む相方の候補（試し打ちの合否で学習した順位づけ）
  python tools/card_embed.py extend dm23ex2-009 dm23bd7-035        # 中核に足す1枚の候補（デッキの組み直しの候補絞り）
  python tools/card_embed.py eval                           # 順位づけの評価（未見の札を含む組の交差検証、登録簿の組の相方検索）
"""
from __future__ import annotations

import argparse
import json
import sys
from itertools import permutations
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dmsim.ai.card_embed import CardEmbedding  # noqa: E402
from dmsim.base.workspace import load_rules  # noqa: E402
from dmsim.discovery import embed_rank as ER  # noqa: E402


def _pool(rules, max_cost=None):
    out = []
    for c, d in rules.cards.items():
        if c.startswith("T") or d.cost is None:
            continue
        if max_cost is not None and isinstance(d.cost, int) and d.cost > max_cost:
            continue
        out.append(c)
    return out


def _show(rules, rows):
    for c, s in rows:
        d = rules.cards[c]
        print(f"{s:8.3f}  {c:16s} {d.name}  (コスト{d.cost} {'/'.join(d.civs)})")


def registry_groups(rules) -> dict[str, list[str]]:
    """評価用: 既知コンボと登録簿の組（2枚以上、同じ札の集合は1つ）。"""
    import yaml
    from dmsim.base import registry
    out, seen = {}, set()
    for c in (yaml.safe_load(registry.KNOWN_COMBOS_PATH.read_text(encoding="utf-8")) or {}).get("combos", []):
        ids = [p["id"] for p in c.get("parts", []) if p.get("role") == "core" and p.get("id") in rules.cards]
        out[f"known:{c['id']}"] = ids
    for e in (yaml.safe_load(registry.PATH.read_text(encoding="utf-8")) or {}).get("entries", []):
        c = e.get("candidate", e)
        out[f"reg:{c['id']}"] = [x["id"] for x in c.get("core", []) if x.get("id") in rules.cards]
    res = {}
    for k, v in out.items():
        key = tuple(sorted({rules.cards[x].id for x in v}))
        if len(key) >= 2 and key not in seen:
            seen.add(key)
            res[k] = list(key)
    return res


def partner_recall(rules, emb, ranker, groups, pool, ks=(10, 50, 200, 1000)) -> dict:
    """登録簿の組の各 (a, b): a の相方候補の中で b が何位か。方式ごとに上位 k の再現率（組ごとの平均）。"""
    res = {}
    cost = ER.card_costs(rules)
    pool = [c for c in pool if emb.has(c)]
    P = np.stack([emb.zn[emb.index[c]] for c in pool])
    pidx = {c: i for i, c in enumerate(pool)}
    for name in ("cos", "ranker"):
        if name == "ranker" and ranker is None:
            continue
        per = []
        for g, cs in groups.items():
            ranks = []
            for a in cs:
                if a not in pidx:
                    continue
                if name == "cos":
                    s = P @ emb.zn[emb.index[a]]
                else:
                    s = ranker.score(ER.extend_features(emb, [a], pool, cost))
                s = s.astype(np.float64)
                s[pidx[a]] = -np.inf
                for b in cs:
                    if b != a and b in pidx:
                        v = s[pidx[b]]
                        ranks.append(1 + np.sum(s > v) + (np.sum(s == v) - 1) / 2)
            if ranks:
                per.append(np.array(ranks))
        res[name] = {f"R@{k}": round(float(np.mean([np.mean(r <= k) for r in per])), 4) for k in ks}
        res[name]["random@200"] = round(200 / len(pool), 4)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "similar", "search", "partners", "extend", "eval"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--max-cost", type=int)
    ap.add_argument("--path", help="埋め込みの保存先（既定 .cache/card_embed/）")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rules = load_rules()
    emb = CardEmbedding.load_or_build(rules, path=a.path, log=print)
    pool = _pool(rules, a.max_cost)
    if a.cmd == "build":
        print(json.dumps(emb.meta, ensure_ascii=False))
        return
    if a.cmd == "similar":
        _show(rules, emb.similar(rules.cards[a.args[0]].id, a.top, pool))
        return
    if a.cmd == "search":
        _show(rules, emb.search_text(" ".join(a.args), a.top, pool))
        return
    emb, ranker = ER.load_ranker(rules, emb)
    if a.cmd in ("partners", "extend"):
        core = [rules.cards[x].id for x in a.args]
        # partners は試し打ちの合否で学習した順位づけ、extend（組み直しの候補）は中核との余弦。
        # 2026-12-16 の測定で、指定デッキの中核以外の札を上位200に入れたのは余弦（ジャシン帝 25〜50%）で、順位づけは 0%
        _show(rules, ER.extend(rules, core, pool, emb, ranker if a.cmd == "partners" else None, a.top))
        return
    rows = ER.load_labels()
    from collections import Counter
    top_card, n_top = (Counter(c for r in rows if r["ok"] for c in r["cards"]).most_common(1) or [(None, 0)])[0]
    rest = [r for r in rows if top_card not in r["cards"]]   # 合格の大半が1枚の札（2026-12 はサガ）を含むので、それ抜きでも測る
    out = {"labels": {"n": len(rows), "pos": sum(r["ok"] for r in rows)},
           "cold_cv": {"embed+static": ER.cold_cv(emb, rows, ER.card_costs(rules)),
                       "static": ER.cold_cv(emb, rows, ER.card_costs(rules), use_emb=False),
                       f"embed+static（{top_card} を含む組を除く）": ER.cold_cv(emb, rest, ER.card_costs(rules)),
                       f"static（{top_card} を含む組を除く）": ER.cold_cv(emb, rest, ER.card_costs(rules), use_emb=False)},
           "partner_recall": partner_recall(rules, emb, ranker, registry_groups(rules), pool)}
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
