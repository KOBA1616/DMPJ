"""経路帳（S5、2026-12-05）: 入口 M ごとに、計画(backplan.plan_all)が出す複数の経路と、対局ログから書き戻した経路ごとの到達率を持ち、
次に使う経路を選び直す。札名の決め打ちなし（経路の識別は backplan.route_signature）。
選択 = 事前（計画の到達確率の見積もり reach_prob）と実測（到達/試行）をベータ事前で混ぜた値が最大の経路。試行が増えるほど実測が効く。
保存は JSON（既定 data/loops/routebook.json）。日次の killrate/auto_hunt から record → choose で回す。

経験の引き継ぎ（2026-12-05）: 鍵は入口名だけ（デッキのハッシュを持たない）、経路の識別子は札IDでなく「部品ごとの入手手段の種類（role_signature）」。
別デッキ・少し違うレシピでも同じ入口×同じ手段の組なら実測を共有する。実際に M に届いた局の段の順は ingest で新しい経路（obs:）として育つ。
容量: prune が鍵ごとに経路数を上限で絞る（試行の少ない・低評価のものから落とす）。"""
from __future__ import annotations

import json
import os
import re

DEFAULT_PATH = "data/loops/routebook.json"
PRIOR_N = 8.0   # 事前の重み（試行数換算）


MAX_SIGS = 12      # 鍵(入口)ごとの経路の上限
OBS_MIN = 3        # 観測した段の順が新しい経路になる最小の到達局数
OBS_MAX = 6        # 観測経路の上限（鍵ごと）


def role_of(card: str, v: dict) -> str:
    """部品1つの役割 = 入手手段の種類（kind）＋ 根が自分自身か。札IDは持たない。"""
    return f"{v.get('kind')}{'@self' if v.get('root') == card else ''}"


def role_signature(chosen: dict) -> str:
    """計画の選択（部品 → {kind, root}）から、デッキに依らない識別子。部品の並びではなく役割の多重集合（ソート）。"""
    return "|".join(sorted(role_of(c, v) for c, v in chosen.items())) or "-"


_LEGACY = re.compile(r"^(?P<c>[^=|]+)=(?P<k>[^:|]+):(?P<r>[^|]*)$")


def legacy_to_role(sig: str) -> str:
    """旧い識別子 `札=kind:根|…` を role_signature 形に直す（札IDが消える）。形式が違えばそのまま返す。"""
    parts = []
    for seg in sig.split("|"):
        m = _LEGACY.match(seg)
        if not m:
            return sig
        parts.append(role_of(m["c"], {"kind": m["k"], "root": m["r"]}))
    return "|".join(sorted(parts))


def migrate(book: dict) -> dict:
    """旧い鍵 `入口@デッキ` と札ID入りの識別子を、入口だけの鍵・役割の識別子へ寄せる（同じ組は試行・到達を足す）。冪等。"""
    out: dict = {}
    for k, row in book.items():
        nk = entry_key(k.split("@")[0])
        dst = out.setdefault(nk, {})
        for sig, r in row.items():
            if sig.startswith("_"):
                dst.setdefault(sig, {}).update(r) if isinstance(r, dict) else None
                continue
            ns = legacy_to_role(sig)
            d = dst.setdefault(ns, {"tries": 0, "reached": 0, "prior": 0.0})
            d["tries"] += r.get("tries", 0)
            d["reached"] += r.get("reached", 0)
            d["prior"] = max(d.get("prior", 0.0), r.get("prior", 0.0))
            if r.get("turn") is not None:
                d["turn"] = min(d.get("turn") or 99, r["turn"])
    return out


def entry_key(entry: str) -> str:
    return entry.replace("/", "_")


def load(path: str = DEFAULT_PATH) -> dict:
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return migrate(json.load(f))
    return {}


def save(book: dict, path: str = DEFAULT_PATH) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(book, f, ensure_ascii=False, indent=1, sort_keys=True)


def register(book: dict, key: str, plans: list) -> None:
    """計画の一覧を key（入口+デッキ等）の下に登録。既存の実測は保つ。"""
    row = book.setdefault(key, {})
    for p in plans:
        sg = sig_of(p)
        r = row.setdefault(sg, {"tries": 0, "reached": 0})
        if not r["tries"] or (p.reach_prob or 0.0) >= r.get("prior", 0.0):   # 実測がまだ無い間は最新の見積もり、あれば高い方
            r.update(prior=p.reach_prob or 0.0, turn=p.turn)


def sig_of(p) -> str:
    """計画の識別子: 役割の識別子（chosen から）。chosen を持たない計画は signature をそのまま使う。"""
    ch = getattr(p, "chosen", None)
    return role_signature(ch) if ch else p.signature


def dedupe(plans: list) -> list:
    """同じ役割の識別子の計画は、見積もりが高い方だけ残す（デッキ違いの札IDの差は別の経路にしない）。"""
    best: dict = {}
    for p in plans:
        sg = sig_of(p)
        if sg not in best or (p.reach_prob or 0.0) > (best[sg].reach_prob or 0.0):
            best[sg] = p
    return list(best.values())


def record(book: dict, key: str, signature: str, reached: int, n: int = 1) -> None:
    """対局の結果（その経路を使って M へ届いたか）を書き戻す。reached = n 局のうち届いた局数（1局なら True/False）。"""
    r = book.setdefault(key, {}).setdefault(signature, {"tries": 0, "reached": 0, "prior": 0.0})
    r["tries"] += n
    r["reached"] += int(reached)


def score(r: dict) -> float:
    pr = r.get("prior", 0.0)
    return (r["reached"] + PRIOR_N * pr) / (r["tries"] + PRIOR_N)


def choose(book: dict, key: str, explore: bool = False) -> str | None:
    """explore=True: まだ一度も試していない経路があれば、その中で事前が最大のものを先に試す（日次の測定で全経路に実測が付く）。"""
    row = {s: r for s, r in (book.get(key) or {}).items() if not s.startswith("_") and "tries" in r}
    if explore:
        fresh = {s: r for s, r in row.items() if not r["tries"]}
        if fresh:
            return max(fresh, key=lambda s: (fresh[s].get("prior", 0.0), -(fresh[s].get("turn") or 99)))
    return max(row, key=lambda s: (score(row[s]), -(row[s].get("turn") or 99)), default=None)


def _stage_order(stage_turn: dict, stages: list) -> list | None:
    """届いた局の段（index → ターン）を到達順の述語リストにする。到達が1段もなければ None。"""
    got = sorted(((t, int(i)) for i, t in (stage_turn or {}).items() if t is not None), key=lambda x: x)
    seq = [stages[i] for _, i in got if 0 <= i < len(stages)]
    return seq or None


def ingest(book: dict, key: str, rows: list, stages: list) -> int:
    """対局の行（measure_assembly の戻り値）から、M に届いた局の段の到達順を観測経路 `obs:` として積む。
    stages = 使った経路の段（preds のリスト）。同じ順が OBS_MIN 局以上たまれば choose の候補になる（prior=観測の到達率）。
    戻り値は積んだ到達局数。"""
    row = book.setdefault(key, {})
    obs = row.setdefault("_obs", {})
    n = 0
    for r in rows:
        if r.get("entry_turn") is None:
            continue
        seq = _stage_order(r.get("stage_turn"), stages)
        if not seq:
            continue
        if seq == [st for st in stages if "all" in st][:len(seq)] and len(seq) == len([st for st in stages if "all" in st]):
            continue   # 計画どおりの順で届いた局は新しい経路ではない（計画された経路の実測に数える）
        sg = _obs_sig(seq)
        o = obs.setdefault(sg, {"n": 0, "turn_sum": 0, "stages": seq})
        o["n"] += 1
        o["turn_sum"] += r["entry_turn"]
        n += 1
    promote(book, key, total=len(rows))
    return n


def _obs_sig(seq: list) -> str:
    import hashlib
    return "obs:" + hashlib.md5(json.dumps(seq, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:8]


def promote(book: dict, key: str, total: int = 0) -> list:
    """観測が OBS_MIN 局以上の順を経路として登録する（prior=観測局数/total の到達率）。上限 OBS_MAX を超えたら少ないものから落とす。"""
    row = book.setdefault(key, {})
    obs = row.get("_obs", {})
    for sg, o in sorted(obs.items(), key=lambda kv: -kv[1]["n"])[:OBS_MAX]:
        if o["n"] >= OBS_MIN:
            r = row.setdefault(sg, {"tries": 0, "reached": 0, "prior": 0.0})
            r["prior"] = max(r.get("prior", 0.0), min(1.0, o["n"] / max(total, o["n"], 1)))
            r["turn"] = round(o["turn_sum"] / o["n"])
            r["observed"] = True
    for sg in sorted(obs, key=lambda x: -obs[x]["n"])[OBS_MAX:]:
        del obs[sg]
    return [s for s in row if s.startswith("obs:")]


def obs_route(book: dict, key: str, sig: str, entry: str, name: str, weight: float = 100.0) -> dict | None:
    """観測経路 sig を、大局観が読む経路(data/loops/route 形)にする。段は観測した到達順。"""
    o = (book.get(key, {}).get("_obs") or {}).get(sig)
    if not o:
        return None
    stages, seen = [], set()
    for i, st in enumerate(o["stages"]):
        allp = st.get("all") if isinstance(st, dict) and "all" in st else None
        if allp is None:
            continue
        k = json.dumps(allp, sort_keys=True, ensure_ascii=False)
        if k not in seen:
            seen.add(k)
            stages.append({"name": f"観測{i + 1}", "weight": weight, "all": allp})
    stages.append({"name": "入口", "weight": 3 * weight, "entry": entry})
    return {"name": name, "generated": "routebook.obs_route", "stages": stages}


def prune(book: dict, max_sigs: int = MAX_SIGS) -> int:
    """鍵ごとに経路を max_sigs 本まで（試行が多い・score が高いものを残す）。観測の元データ _obs も OBS_MAX まで。落とした本数を返す。"""
    dropped = 0
    for key, row in book.items():
        sigs = [s for s in row if not s.startswith("_")]
        if len(sigs) > max_sigs:
            for s in sorted(sigs, key=lambda s: (row[s]["tries"] > 0, score(row[s])), reverse=True)[max_sigs:]:
                del row[s]
                dropped += 1
    return dropped
