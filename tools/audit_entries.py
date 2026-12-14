"""登録簿の入口(entry)の点検。日次実行にも使える。
  python tools/audit_entries.py                 # 静的点検(速い): 入口ファイルの有無・名前の整合・旧定義(_v1)・孤立ファイル・証明書の起点
  python tools/audit_entries.py --reduce ID     # minimal_board で最小Mを求め直し、現行の入口より小さければ提案を logs/audit_entries/ に書く(遅い、数分)
  python tools/audit_entries.py --reach --deck data/decks/X.yaml [--orders 30]   # 各入口の4T以内到達を reach_oracle で一覧
入口はループの最小パーツだけ(フィニッシュは段2)。*_v1 は誤った旧定義。終了コード: 問題があれば 1。"""
import argparse, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dmsim.base import registry as R

ENTRY_DIR = ROOT / "data" / "loops" / "entry"


def audit(reg_path=None) -> dict:
    rows = R.entries(reg_path) if reg_path else R.entries()
    problems, info = [], []
    used = set()
    for r in rows:
        rid, typ = r["id"], r.get("types") or []
        e = r.get("entry")
        if not e:
            if "loop" in typ:
                problems.append((rid, "loop 型なのに入口ファイルが無い"))
            else:
                info.append((rid, "入口なし(" + ",".join(typ) + ")"))
            continue
        p = ROOT / e
        used.add(p.resolve())
        if not p.exists():
            problems.append((rid, f"入口ファイルが無い: {e}")); continue
        stem = p.stem
        if stem.endswith("_v1"):
            problems.append((rid, f"旧定義(_v1)の入口を指している: {e}（現行の入口へ置き換える）"))
        elif stem != rid and p.parent.name == "auto" and stem != rid:
            problems.append((rid, f"登録簿のidと入口のファイル名が違う: {stem}"))
        wins = {c["id"] for c in r.get("core") or [] if c.get("part") == "win"}
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            fin = sorted({m["match"]["name"] for m in d.get("minimal") or [] if m["match"].get("name") in wins and m.get("zone") == "bz"})
            if fin:   # 場に出ている勝ち手段（part=win）は入口の最小パーツでない（段2の札）。--drop-finishers で外せるか確かめる
                info.append((rid, f"入口の場にフィニッシュ札: {fin}"))
            if not d.get("minimal"):
                problems.append((rid, "入口の minimal が空"))
        except Exception as ex:   # noqa: BLE001
            problems.append((rid, f"入口が読めない: {ex}"))
        if "loop" in typ and not (r.get("certificate") or {}).get("moves") and not R.cert_row(rid):
            info.append((rid, "自動証明書なし（minimal_board の縮約は証明書の起点が要る）"))
    # 棄却側(rejected)・経路の段(route_stages)のファイル欠落（日次のコミットに入口・経路のファイルが入らなかった時に出る。測定は欠落行を飛ばす）
    reg = R.load() if not reg_path else R.load(reg_path)
    missing = []
    for r in reg["rejected"]:
        e = r.get("entry")
        if e and not (ROOT / e).exists():
            missing.append((r["id"], f"棄却行の入口ファイルが無い: {e}"))
    for r in rows + reg["rejected"]:
        rs = r.get("route_stages")
        if isinstance(rs, str) and not (ROOT / "data" / "loops" / "route" / f"{rs}.yaml").exists():
            missing.append((r["id"], f"経路の段ファイルが無い: {rs}"))
    orphans = sorted(str(p.relative_to(ROOT)) for p in ENTRY_DIR.rglob("*.json") if p.resolve() not in used and p.parent.name != "auto")
    return {"n": len(rows), "problems": problems, "info": info, "orphans": orphans, "missing": missing}


def reduce_entry(rid: str, write: bool = False) -> dict:
    """証明書の種類に合わせて縮約する: 周の目録(laps>1・inner でない)は cycle=True、inner（play: 起点）は証明書の選択列を再生、他は attack 起点の find_loop。"""
    from dmsim.base.workspace import load_rules
    from dmsim.base.loopspec import LoopSpec
    from dmsim.discovery import minboard as MB
    row = R.get(rid)
    crow = R.cert_row(rid) or row
    cert = crow.get("certificate") or {}
    origin = cert.get("origin")
    if not row or not row.get("entry") or not origin:
        return {"id": rid, "skipped": "入口か証明書の起点が無い"}
    rules = load_rules()
    ls = LoopSpec.from_json((ROOT / row["entry"]).read_text(encoding="utf-8"))
    kw = {"max_nodes": 800}
    if (cert.get("laps") or 0) > 1 and not cert.get("inner"):
        return {"id": rid, "skipped": "周の目録から導いたサイクル: Mは選択列から求め済み（pipeline の catalog_M）で、縮約の対象外。縮約の判定は周の目録に対応していない"}
    if cert.get("inner"):
        kw["inner_keys"] = cert["moves"][0]
        kw["keep"] = {c["id"] for c in row.get("core") or []}
    elif (cert.get("laps") or 0) > 1:
        kw["cycle"] = True
    k = origin if origin.startswith(("attack:", "play:")) else f"attack:{origin}:player"
    spec = MB.board_spec(ls, 1)
    if cert.get("inner"):   # inner の証明書は山札から引く札（選択キーに札IDが入る）に依る。山札が filler だと再生が通らないので、入口の山札・盾を残して縮約する
        from dmsim.eval import loop_entry as LE
        full = LE.entry_spec(ls, 1)
        for z in ("deck", "shield"):
            if full["p0"].get(z):
                spec["p0"][z] = list(full["p0"][z])
        for z in ("deck_exact", "deck_left"):
            if z in full: spec[z] = full[z]
    try:
        mb = MB.minimal_board(rules, spec, k, name=rid, **kw)
    except AssertionError:
        return {"id": rid, "failed": "現行の入口の盤面でループが成立しない" + ("（inner: 証明書の再生が縮約用の盤面で通らない既知の限界。pipeline は渡された盤面をMとして扱う）" if cert.get("inner") else ""), "mode": "inner" if cert.get("inner") else ("cycle" if kw.get("cycle") else "attack")}
    if cert.get("inner"):   # 縮約のために残した山札・盾は M の条件ではない
        from dataclasses import replace as _rep
        mb.loopspec = _rep(mb.loopspec, minimal=[p for p in mb.loopspec.minimal if p.zone not in ("deck", "shield")])
    cur = sum(p.n for p in ls.minimal)
    new = sum(p.n for p in mb.loopspec.minimal)
    out = {"id": rid, "current": cur, "reduced": new, "removed": len(mb.removed), "tests": mb.tests, "mode": "inner" if cert.get("inner") else ("cycle" if kw.get("cycle") else "attack"),
           "minimal": [(p.match.get("name"), p.n, p.zone) for p in mb.loopspec.minimal]}
    if new < cur or write:
        d = ROOT / "logs" / "audit_entries"; d.mkdir(parents=True, exist_ok=True)
        (d / f"{rid}_min.json").write_text(mb.loopspec.to_json(), encoding="utf-8")
        out["proposal"] = str((d / f"{rid}_min.json").relative_to(ROOT))
    return out


def run_daily(seconds: float = 300, orders: int = 30, width: int = 200) -> dict:
    """日次用: 静的点検＋4T到達の一覧。到達は未測定（logs/reach_oracle に無い）の入口だけ、残り時間の範囲で回す（新しく登録されたループにも自動で当たる）。"""
    import time
    from collections import Counter
    from dmsim.cards.decks import load_deck
    t0 = time.time()
    rep = audit()
    decks = sorted((ROOT / "data" / "decks").glob("*.yaml")) + sorted((ROOT / "data" / "decks" / "auto").glob("*.yaml"))
    decks = [d for d in decks if "fill" not in d.stem]
    reach, skipped = [], []
    for r in R.entries():
        e = r.get("entry")
        if not e or "loop" not in (r.get("types") or []) or Path(e).stem.endswith("_v1") or not (ROOT / e).exists():
            continue
        name = Path(e).relative_to("data/loops/entry").with_suffix("").as_posix()
        need = Counter()
        for p in json.loads((ROOT / e).read_text(encoding="utf-8"))["minimal"]:
            if p["match"].get("name"): need[p["match"]["name"]] += p["n"]
        deck = None
        for d in decks:
            try:
                have = Counter(load_deck(str(d)))
            except Exception:   # noqa: BLE001
                continue
            if all(have[c] >= min(n, 4) for c, n in need.items()):
                deck = d; break
        if deck is None:
            skipped.append((r["id"], "入口の札が揃うデッキが無い")); continue
        out = ROOT / "logs" / "reach_oracle" / f"{name.replace('/', '_')}_{deck.stem}.json"
        if out.exists():
            continue
        if time.time() - t0 > seconds:
            skipped.append((r["id"], "予算切れ（翌日に続き）")); continue
        subprocess.run([sys.executable, "tools/reach_oracle.py", "--entry", name, "--deck", str(deck.relative_to(ROOT)),
                        "--orders", str(orders), "--width", str(width), "--max-own-turn", "4"], cwd=ROOT, capture_output=True)
        if out.exists():
            rows = json.loads(out.read_text())
            reach.append({"id": r["id"], "deck": deck.stem, "reached_4t": sum(1 for x in rows if x["reached"]), "orders": len(rows)})
    return {"audit_problems": rep["problems"], "missing_files": rep["missing"], "orphans": rep["orphans"], "reach": reach, "skipped": skipped, "params": {"orders": orders, "width": width, "max_own_turn": 4}, "seconds": round(time.time() - t0)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reduce", nargs="*", help="最小Mを求め直す登録簿のid")
    ap.add_argument("--harden", nargs="*", help="入口Mを補強する登録簿のid（手札の自由枠を戻して段1・段2が増える札を M に入れる。提案を logs/audit_entries/ に書く）")
    ap.add_argument("--drop-finishers", nargs="*", help="入口Mからフィニッシュ（core の win 札・場の札で、外しても段1が落ちないもの）を外す提案を logs/audit_entries/ に書く")
    ap.add_argument("--reach", action="store_true"); ap.add_argument("--deck")
    ap.add_argument("--orders", type=int, default=30); ap.add_argument("--width", type=int, default=200)
    a = ap.parse_args()
    rep = audit()
    print(f"登録簿 {rep['n']} 件")
    for rid, m in rep["problems"]: print("NG ", rid, m)
    for rid, m in rep["info"]: print("   ", rid, m)
    for rid, m in rep["missing"]: print("欠落", rid, m)
    for o in rep["orphans"]: print("孤立(登録簿から参照なし)", o)
    for rid in a.reduce or []:
        print(reduce_entry(rid))
    for rid in a.harden or []:
        from dmsim.base.workspace import load_rules
        from dmsim.base.loopspec import LoopSpec
        from dmsim.discovery.harden import harden_entry
        row = R.get(rid); ls = LoopSpec.from_json((ROOT / row["entry"]).read_text(encoding="utf-8"))
        new, rep = harden_entry(load_rules(), ls)
        d = ROOT / "logs" / "audit_entries"; d.mkdir(parents=True, exist_ok=True)
        (d / f"{rid}_hard.json").write_text(new.to_json(), encoding="utf-8")
        print(rid, json.dumps(rep, ensure_ascii=False))
    for rid in a.drop_finishers or []:
        from dmsim.base.workspace import load_rules
        from dmsim.base.loopspec import LoopSpec
        from dmsim.discovery.harden import drop_finishers
        row = R.get(rid); ls = LoopSpec.from_json((ROOT / row["entry"]).read_text(encoding="utf-8"))
        new, rep = drop_finishers(load_rules(), ls, {c["id"] for c in row.get("core") or [] if c.get("part") == "win"})
        d = ROOT / "logs" / "audit_entries"; d.mkdir(parents=True, exist_ok=True)
        (d / f"{rid}_nofin.json").write_text(new.to_json(), encoding="utf-8")
        print(rid, json.dumps(rep, ensure_ascii=False))
    if a.reach:
        if not a.deck: ap.error("--reach には --deck が要る")
        for r in R.entries():
            e = r.get("entry")
            if e and "loop" in (r.get("types") or []) and not Path(e).stem.endswith("_v1"):
                name = Path(e).relative_to("data/loops/entry").with_suffix("").as_posix()
                subprocess.run([sys.executable, "tools/reach_oracle.py", "--entry", name, "--deck", a.deck,
                                "--orders", str(a.orders), "--width", str(a.width), "--max-own-turn", "4"], cwd=ROOT)
    return 1 if rep["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
