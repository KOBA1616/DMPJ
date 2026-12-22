#!/usr/bin/env python3
"""対局と推論と学習の速さを、その場のマシンで測る（Kaggle のノートブック用。dmsim は要らない）。

  python bench.py --pack <kaggle_pack.py が作ったフォルダ> --out result.json [--seconds 20]

測るもの:
  1. マシン: CPU コア数・メモリ・GPU
  2. 対局だけ（ランダム方策、Rust 一括）: 1スレッドと全スレッド
  3. 対局＋まとめ推論（VecEnv と Transformer。大きさ2種）: GPU があれば GPU、無ければ CPU
  4. 学習だけ（3 で集めた局面で順伝播＋逆伝播）
  5. まとめ: 12時間で回せる局数と、どこが律速か
ここでのモデルは速さを測るためのもので、強さは見ない（重みは乱数のまま）。
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import threading
import time
from pathlib import Path

import numpy as np

HOURS = 12


def machine() -> dict:
    out = {"cores": len(os.sched_getaffinity(0)), "python": platform.python_version(), "glibc": platform.libc_ver()[1]}
    for line in open("/proc/cpuinfo"):
        if line.startswith("model name"):
            out["cpu"] = line.split(":", 1)[1].strip()
            break
    out["ram_gb"] = round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    try:
        import torch
        out["torch"] = torch.__version__
        out["gpus"] = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
    except ImportError:
        out["gpus"] = []
    return out


class Pack:
    def __init__(self, root: str):
        root = Path(root)
        self.bundle = (root / "rules_bundle.json").read_text(encoding="utf-8")
        self.vocab = (root / "vocab.json").read_text(encoding="utf-8")
        self.n_vocab = len(json.loads(self.vocab)) + 1
        self.specs = json.loads((root / "decks.json").read_text(encoding="utf-8"))  # 名前 -> new_game の設定

    def states(self, n: int, seed: int = 0) -> list[str]:
        """3デッキの総当たり（同じデッキどうしを含む）の初期局面を n 局ぶん作る。"""
        import dmcore
        names = sorted(self.specs)
        out = []
        for g in range(n):
            a, b = names[g % len(names)], names[(g // len(names)) % len(names)]
            sa, sb = self.specs[a], self.specs[b]
            spec = dict(sa, decks=[sa["deck"], sb["deck"]], multi_civ={**sa["multi_civ"], **sb["multi_civ"]},
                        seed=seed + g, first_player=(g // 9) % 2)
            del spec["deck"]
            out.append(dmcore.State.new_game(json.dumps(spec)).to_json())
        return out


def bench_random(pack: Pack, threads: int, seconds: float) -> dict:
    import dmcore
    os.environ["DMSIM_THREADS"] = str(threads)
    # 1回の呼び出しに載るルールの読み込み時間を差し引くため、少ない局数で先に測る
    games = 200 * threads
    st = pack.states(games)
    t = time.perf_counter()
    dmcore.run_batch(pack.bundle, json.dumps(st[:1]), "random", 1)
    load = time.perf_counter() - t
    total = dec = 0
    t0 = time.perf_counter()
    calls = 0
    while time.perf_counter() - t0 < seconds:
        r = json.loads(dmcore.run_batch(pack.bundle, json.dumps(st), "random", calls))
        calls += 1
        total += len(r)
        dec += sum(x["decisions"] for x in r)
    dt = time.perf_counter() - t0 - load * calls
    return {"threads": threads, "games_per_s": round(total / dt, 1), "decisions_per_s": round(dec / dt), "decisions_per_game": round(dec / total, 1)}


def make_model(n_vocab: int, d: int, layers: int):
    import torch
    from torch import nn

    class Net(nn.Module):
        """場・手札などの札、全体の数値、選択肢を1列に並べて読む小さな Transformer。"""

        def __init__(self):
            super().__init__()
            self.emb = nn.Embedding(n_vocab, 64)
            self.zone = nn.Embedding(12, d)  # 10 領域＋全体＋選択肢
            self.tok, self.glob, self.opt = nn.Linear(64 + 8, d), nn.Linear(12, d), nn.Linear(64 + 6, d)
            layer = nn.TransformerEncoderLayer(d, max(4, d // 64), 4 * d, 0.0, "gelu", batch_first=True, norm_first=True)
            self.enc = nn.TransformerEncoder(layer, layers, enable_nested_tensor=False)
            self.norm, self.pi, self.v = nn.LayerNorm(d), nn.Linear(d, 1), nn.Linear(d, 1)

        def forward(self, x):
            n, t = x["tok_defn"].shape
            o = x["opt_defn"].shape[1]
            a = self.tok(torch.cat([self.emb(x["tok_defn"]), x["tok_num"]], -1)) + self.zone(x["tok_zone"])
            g = self.glob(x["glob"])[:, None] + self.zone.weight[10]
            b = self.opt(torch.cat([self.emb(x["opt_defn"]), x["opt_num"]], -1)) + self.zone.weight[11]
            pos = torch.arange(max(t, o), device=a.device)
            pad = torch.cat([torch.zeros(n, 1, dtype=torch.bool, device=a.device), pos[None, :t] >= x["T"][:, None], pos[None, :o] >= x["O"][:, None]], 1)
            h = self.norm(self.enc(torch.cat([g, a, b], 1), src_key_padding_mask=pad))
            return self.pi(h[:, 1 + t:])[..., 0].float().masked_fill(pad[:, 1 + t:], -1e9), self.v(h[:, 0])[..., 0].float()

    return Net()


KEYS = {"tok_defn": ("<i4", ()), "tok_zone": ("<i4", ()), "tok_num": ("<f4", (8,)), "opt_defn": ("<i4", ()), "opt_num": ("<f4", (6,)), "glob": ("<f4", (12,))}


def to_batch(ob: dict, dev):
    import torch
    n, t, o = ob["n"], ob["t"], ob["o"]
    meta = np.frombuffer(ob["meta"], "<i4").reshape(n, 7)
    x = {}
    for k, (dt, tail) in KEYS.items():
        shape = (n, *tail) if k == "glob" else (n, t if k.startswith("tok") else o, *tail)
        x[k] = torch.from_numpy(np.frombuffer(ob[k], dt).reshape(shape).copy()).to(dev, non_blocking=True)
    m = torch.from_numpy(meta.copy()).to(dev, non_blocking=True)
    x["T"], x["O"] = m[:, 3], m[:, 4]
    return x, meta


def amp(dev):
    import torch
    return torch.autocast("cuda", torch.float16) if str(dev).startswith("cuda") else torch.autocast("cpu", enabled=False)


def bench_actor(pack: Pack, net, dev, slots: int, groups: int, seconds: float, keep: int = 0) -> tuple[dict, list]:
    """groups 組の VecEnv を別スレッドで回す（片方が対局を進める間に、もう片方が推論する）。"""
    import dmcore
    import torch
    os.environ["DMSIM_THREADS"] = "0"
    per = slots // groups
    envs = [dmcore.VecEnv(pack.bundle, pack.vocab, per) for _ in range(groups)]
    pool = pack.states(max(512, per))
    tot = [dict(dec=0, games=0, env=0.0, net=0.0, err=0) for _ in range(groups)]
    kept: list = []
    lock = threading.Lock()   # GPU へ同時に入れない
    start, stop = [0.0], [0.0]
    barrier = threading.Barrier(groups, action=lambda: (start.__setitem__(0, time.perf_counter()), stop.__setitem__(0, time.perf_counter() + seconds)))

    @torch.no_grad()
    def decide(ob):
        x, meta = to_batch(ob, dev)
        with amp(dev):
            logits, _ = net(x)
        # 複数選ぶ判断は、乱数を足した点数の上位 k 個（重複なしの抽選と同じ）
        g = logits - torch.log(-torch.log(torch.rand_like(logits).clamp_(1e-9, 1 - 1e-7)))
        kmax = int(np.minimum(np.maximum(meta[:, 5], np.minimum(1, meta[:, 6])), meta[:, 4]).max(initial=1)) or 1
        top = g.topk(min(kmax, g.shape[1]), 1).indices.cpu().numpy() if g.shape[1] else np.zeros((len(meta), 0), int)
        ks = np.minimum(np.maximum(meta[:, 5], np.minimum(1, meta[:, 6])), meta[:, 4])
        return x, [row[:k] for row, k in zip(top.tolist(), ks.tolist())]

    def work(i):
        env, c = envs[i], tot[i]
        env.push((pool * (2 * per // len(pool) + 1))[:2 * per])
        for _ in range(40 if slots > 64 else 5):    # 開始直後は全局が同じ段階なので、少しばらけてから測る
            env.step(decide(env.observe())[1])
            if env.queued() < per:
                env.push(pool[:per])
        env.take_results()
        barrier.wait()
        while time.perf_counter() < stop[0]:
            ob = env.observe()
            with lock:
                t1 = time.perf_counter()
                x, ch = decide(ob)
                c["net"] += time.perf_counter() - t1
            if len(kept) < keep:
                kept.append(x)
            t1 = time.perf_counter()
            env.step(ch)
            c["env"] += time.perf_counter() - t1
            c["dec"] += len(ch)
            if env.queued() < per:
                r = json.loads(env.take_results())
                c["games"] += len(r)
                c["err"] += sum("error" in q for q in r)
                env.push(pool[:per])
        r = json.loads(env.take_results())
        c["games"] += len(r)
        c["err"] += sum("error" in q for q in r)

    ts = [threading.Thread(target=work, args=(i,)) for i in range(groups)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    dt = time.perf_counter() - start[0]
    dec, games = sum(c["dec"] for c in tot), sum(c["games"] for c in tot)
    return {"slots": slots, "groups": groups, "games_per_s": round(games / dt, 1), "decisions_per_s": round(dec / dt), "games": games,
            "errors": sum(c["err"] for c in tot), "env_time": round(sum(c["env"] for c in tot) / dt, 2), "net_time": round(sum(c["net"] for c in tot) / dt, 2)}, kept


def bench_learner(net, dev, batches: list, size: int, seconds: float) -> dict:
    import torch
    batches = [{k: v[:size] for k, v in b.items()} for b in batches]
    opt = torch.optim.AdamW(net.parameters(), 1e-5)
    scaler = torch.amp.GradScaler("cuda", enabled=str(dev).startswith("cuda"))

    def one(b):
        with amp(dev):
            logits, v = net(b)
        loss = -torch.log_softmax(logits, 1)[:, 0].mean() * 0.01 + v.square().mean()
        opt.zero_grad(set_to_none=True)
        scaler.scale(loss).backward()
        scaler.step(opt)
        scaler.update()
        return loss

    float(one(batches[0]).detach())
    n, i, t0 = 0, 0, time.perf_counter()
    while time.perf_counter() - t0 < seconds:
        b = batches[i % len(batches)]
        loss = one(b)
        i += 1
        n += len(b["glob"])
        if i % 8 == 0:
            float(loss.detach())
    float(loss.detach())
    return {"batch": size, "samples_per_s": round(n / (time.perf_counter() - t0))}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True)
    ap.add_argument("--out", default="result.json")
    ap.add_argument("--seconds", type=float, default=20)
    ap.add_argument("--slots", default="", help="同時に進める局数（カンマ区切り）。既定は GPU なら 512,2048、CPU なら 256")
    a = ap.parse_args()
    pack = Pack(a.pack)
    res = {"machine": machine(), "random": [], "models": []}

    def show(*x):
        print(*x, flush=True)
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    show("マシン", res["machine"])
    cores = res["machine"]["cores"]
    for th in sorted({1, cores}):
        res["random"].append(bench_random(pack, th, a.seconds / 2))
        show("対局だけ", res["random"][-1])
    try:
        import torch
    except ImportError:
        show("torch が無いので、ここまで")
        return
    dev = "cuda:0" if res["machine"]["gpus"] else "cpu"
    slots = [int(s) for s in a.slots.split(",")] if a.slots else ([512, 2048] if dev != "cpu" else [256])
    for name, d, layers in (("小（幅128・3層）", 128, 3), ("中（幅256・3層）", 256, 3)):
        torch.manual_seed(0)
        net = make_model(pack.n_vocab, d, layers).to(dev)
        emb = net.emb.weight.numel()
        m = {"name": name, "device": dev, "params_without_card_table": sum(p.numel() for p in net.parameters()) - emb, "card_table": emb, "actor": []}
        res["models"].append(m)
        kept: list = []
        for s in slots:
            for groups in (1, 2):
                r, k = bench_actor(pack, net, dev, s, groups, a.seconds, 16)
                kept = k or kept
                m["actor"].append(r)
                show("対局＋推論", name, r)
        m["learner"] = bench_learner(net, dev, kept, min(len(kept[0]["glob"]), 1024), a.seconds / 2)
        show("学習だけ", name, m["learner"])
        best = max(m["actor"], key=lambda r: r["decisions_per_s"])
        per_game = res["random"][-1]["decisions_per_game"]
        A, L = best["decisions_per_s"], m["learner"]["samples_per_s"]
        both = 1 / (1 / A + 1 / L)     # 同じ装置で交互に回し、各局面を1回ずつ学ぶ場合
        two = min(A, L) if len(res["machine"]["gpus"]) > 1 else None   # 1枚目が対局、2枚目が学習
        m["summary"] = {"games_12h_actor_only": round(A / per_game * 3600 * HOURS), "games_12h_with_learning_1gpu": round(both / per_game * 3600 * HOURS),
                        "games_12h_with_learning_2gpu": two and round(two / per_game * 3600 * HOURS),
                        "bottleneck": "推論" if best["net_time"] > best["env_time"] else "対局"}
        show("12時間の見積もり", name, m["summary"])
    show("終わり。", a.out, "を渡してください")


if __name__ == "__main__":
    main()
