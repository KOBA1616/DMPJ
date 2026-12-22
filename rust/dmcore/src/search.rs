//! 目標の局面 M への到達探索（Python の dmsim/search/reachsearch.reach_target）を Rust の中だけで回す試作。
//! 展開の順・候補の並び・点数・重複除外は Python と同じにする（tests/test_rust_beam.py）。
//! 見えない札の扱い（決定化・分布の分岐）は Python 側に残し、ここは渡された局面を探すだけ。
//! 札の名前には頼らない。目標は「区域ごとの、条件に合う札の枚数」として受け取る。
use crate::engine::{EngErr, Engine};
use blake2::digest::{Update, VariableOutput};
use blake2::Blake2bVar;
use serde::Deserialize;
use crate::val::Value;
use std::collections::HashSet;
use std::sync::Arc;

type R<T> = Result<T, EngErr>;

#[derive(Deserialize)]
pub struct Pred {
    zones: Vec<String>,
    owner: usize,
    defns: HashSet<String>, // 条件に合う札の定義ID（型・文明などの判定は Python 側で済ませる）
    op: String,
    n: i64,
}

#[derive(Deserialize)]
pub struct Spec {
    me: i64,
    width: usize,
    max_depth: usize,
    max_turn: i64,
    max_cands: usize,
    settled: bool,
    preds: Vec<Pred>,
    gy_total: i64,
    state_defns: HashSet<String>, // 常在の勝利条件などの能力（kind: state）を持つ札
    counter_zones: HashSet<String>, // 鍵に枚数だけを入れる区域（zones.yaml の counter）
    weights: W,
    goal_w: f64,
    pend_w: f64,
    own_shield_w: f64,
    prev_keys: Vec<Value>, // 探索の前の記録の末尾3件の keys（解決途中の局面の区別に使う）
}

#[derive(Deserialize)]
struct W {
    shield: f64,
    threat: f64,
    mana: f64,
    hand: f64,
    board: f64,
    opp_deck: f64,
    deck_danger: f64,
    max_mana: i64,
    deck_keep: i64,
}

struct Link {
    entry: Value,
    prev: Path,
}
type Path = Option<Arc<Link>>;

struct Node {
    eng: Engine, // log は空にしておき、手順は path に持つ（局面の複製を軽くする）
    path: Path,
    live: bool, // 自分の決定待ち（false は終局か、上限ターンを超えて打ち切り）
}

pub struct Out {
    pub reached: bool,
    pub nodes: i64,
    pub best_fraction: f64,
    pub fin: Option<(Engine, String)>,       // 届いた局面と、そこまでの手順
    pub best: Option<(f64, Engine, String)>, // 点数が最大の局面（届かなかった時の投票用）
}

fn log_json(p: &Path) -> String {
    let mut v = vec![];
    let mut cur = p;
    while let Some(l) = cur {
        v.push(l.entry.clone());
        cur = &l.prev;
    }
    v.reverse();
    Value::Array(v).to_string()
}

fn opts(e: &Engine) -> (&Value, &[Value]) {
    let d = e.s.waiting.as_ref().unwrap();
    (d, d["options"].as_array().map_or(&[], |a| a.as_slice()))
}

fn key_of(o: &Value) -> &str {
    o["key"].as_str().unwrap_or("")
}

/// 相手役（マナを置くだけ。Python の turn.charge_only_policy）
fn opponent(e: &Engine) -> Vec<i64> {
    let (d, os) = opts(e);
    if d["kind"] == "charge" {
        if let Some(i) = os.iter().position(|o| key_of(o) != "pass") {
            return vec![i as i64];
        }
    }
    for k in ["pass", "no_block", "no", "decline"] {
        if let Some(i) = os.iter().position(|o| key_of(o) == k) {
            return vec![i as i64];
        }
    }
    (0..d["min"].as_i64().unwrap_or(0)).collect()
}

/// 1手答えて、手順に足す
fn play(e: &mut Engine, path: &mut Path, choice: Vec<i64>) -> R<()> {
    e.answer(choice)?;
    let entry = e.log.pop().unwrap();
    *path = Some(Arc::new(Link { entry, prev: path.take() }));
    Ok(())
}

impl Node {
    /// 相手の決定を相手役に答えさせながら、自分の決定まで進める（bestfirst._Settler）
    fn settle(&mut self, sp: &Spec) -> R<()> {
        loop {
            self.live = false;
            if !self.eng.run_to_decision()? || self.eng.s.turn > sp.max_turn {
                return Ok(());
            }
            if self.eng.s.waiting.as_ref().unwrap()["player"].as_i64() == Some(sp.me) {
                self.live = true;
                return Ok(());
            }
            let c = opponent(&self.eng);
            play(&mut self.eng, &mut self.path, c)?;
        }
    }

    fn kind(&self) -> Option<&str> {
        if self.live { self.eng.s.waiting.as_ref().unwrap()["kind"].as_str() } else { None }
    }

    fn quiet(&self) -> bool {
        self.kind().map_or(true, |k| k == "main" || k == "charge")
    }

    fn defns<'a>(&'a self, z: &str, p: usize) -> impl Iterator<Item = &'a String> + 'a {
        self.eng.s.zones[z][p].iter().map(move |&c| &self.eng.s.cards[c as usize].defn)
    }

    /// (目標を満たすか, 充足率)。Python の MinimalGoal
    fn goal(&self, sp: &Spec) -> (bool, f64) {
        let gy = self.eng.s.zones["graveyard"][0].len() as i64;
        let (mut ok, mut have, mut need) = (gy >= sp.gy_total, 0, sp.gy_total);
        for p in &sp.preds {
            let k = p.zones.iter().map(|z| self.defns(z, p.owner).filter(|d| p.defns.contains(*d)).count() as i64).sum::<i64>();
            ok &= match p.op.as_str() {
                ">=" => k >= p.n,
                "<=" => k <= p.n,
                _ => k == p.n,
            };
            if p.op == ">=" {
                need += p.n;
                have += k.min(p.n);
            }
        }
        have += gy.min(sp.gy_total);
        (ok, have as f64 / if need == 0 { 1 } else { need } as f64)
    }

    fn met(&self, sp: &Spec, ok: bool) -> bool {
        ok && (!sp.settled || self.quiet()) && self.eng.s.turn <= sp.max_turn
    }

    /// 葉の評価＋待機中の誘発＋自分の盾（bestfirst.priority）。足す順も Python と同じ
    fn priority(&self, sp: &Spec) -> f64 {
        let f = self.eng.eval_feats(sp.me);
        let (sh, breaks, deck, mana, hand, board, odeck) = (f[0], f[1], f[2], f[3], f[4], f[5], f[6]);
        let w = &sp.weights;
        let mut v = 0.0 - w.shield * sh as f64 + w.threat * breaks.min(sh + 1) as f64 + w.mana * mana as f64 + w.hand * hand as f64
            + w.board * board as f64 + w.opp_deck * (40 - odeck) as f64 - w.deck_danger * (w.deck_keep - deck).max(0) as f64;
        v += sp.pend_w * self.eng.s.pending.iter().filter(|p| p["controller"].as_i64() == Some(sp.me)).count() as f64;
        let me = sp.me as usize;
        if self.defns("bz", me).chain(self.defns("hand", me)).any(|d| sp.state_defns.contains(d)) {
            v += sp.own_shield_w * self.eng.s.zones["shield"][me].len() as f64;
        }
        v
    }

    /// 既訪問の鍵。Python の (abstract(in_turn), 山札の並び, カウンタ, マナ, 解決途中なら直前3手) と同じ区別をする
    fn key(&self, sp: &Spec) -> [u8; 16] {
        let (e, s) = (&self.eng, &self.eng.s);
        let name = |c: i64| s.cards[c as usize].defn.as_str();
        let mut b = String::with_capacity(4096);
        let put = |b: &mut String, mut xs: Vec<String>| {
            xs.sort_unstable();
            for x in &xs {
                b.push_str(x);
                b.push('\u{1}');
            }
            b.push('\u{2}');
        };
        let names = |cs: &[i64]| -> String {
            let mut v: Vec<&str> = cs.iter().map(|&c| name(c)).collect();
            v.sort_unstable();
            v.join("\u{3}")
        };
        b.push_str(&format!("{}|{}|{}\u{2}", s.active, s.step, s.turn));
        put(&mut b, e.bz_tops(None).iter().map(|&c| {
            let k = &s.cards[c as usize];
            format!("{}|{}|{}|{}|{}", k.controller, k.defn, k.tapped, k.entered_turn == s.turn, names(&k.under))
        }).collect());
        put(&mut b, s.pending.iter().map(|p| format!("{}|{}|{}|{}|{}", p["kind"], p["defn"], p["ab"], p["controller"], p["win"])).collect());
        put(&mut b, s.continuous.iter().map(|ce| {
            let live: Vec<i64> = ce["affected"].as_array().map_or(vec![], |a| a.iter().filter(|r| e.alive(r)).map(|r| r[0].as_i64().unwrap()).collect());
            format!("{}|{}|{}|{}", ce["mod"], ce["duration"], names(&live), ce["filter"])
        }).collect());
        b.push_str(&names(&s.hold));
        b.push('\u{2}');
        for t in &s.tasks {
            b.push_str(&format!("{}|{}|{}|{}|{}\u{1}", t["t"], t["phase"], t["pc"], t["i"], t["sub"]));
        }
        b.push('\u{2}');
        let (d, os) = opts(e);
        b.push_str(&format!("{}|{}\u{2}", d["kind"], d["player"]));
        put(&mut b, os.iter().map(|o| key_of(o).to_string()).collect());
        put(&mut b, s.delayed.iter().map(|d| format!("{}|{}|{}", d["when"], d["effect"], d["duration"])).collect());
        put(&mut b, s.step_mods.iter().map(|m| m.to_string()).collect());
        for p in 0..2usize {
            put(&mut b, s.zones["shield"][p].iter().map(|&c| &s.cards[c as usize]).filter(|k| !k.under.is_empty()).map(|k| {
                let set: std::collections::BTreeSet<&str> = k.under.iter().map(|&u| name(u)).collect();
                format!("{}|{}", k.defn, set.into_iter().collect::<Vec<_>>().join("\u{3}"))
            }).collect());
            b.push_str(&format!("{}|{}\u{2}", s.zones["shield"][p].iter().map(|&c| s.cards[c as usize].under.len()).sum::<usize>(),
                s.zones["mana"][p].iter().filter(|&&c| !s.cards[c as usize].tapped).count()));
        }
        for (z, zd) in &e.rules.zones {
            if zd.shared {
                continue;
            }
            for p in 0..2usize {
                if sp.counter_zones.contains(z) {
                    b.push_str(&s.zones[z.as_str()][p].len().to_string());
                } else {
                    b.push_str(&names(&s.zones[z.as_str()][p]));
                }
                b.push('\u{2}');
            }
        }
        for &c in &s.zones["deck"][sp.me as usize] {
            b.push_str(name(c));
            b.push('\u{1}');
        }
        b.push('\u{2}');
        put(&mut b, (0..2).flat_map(|p| s.zones["mana"][p].iter()).map(|&c| format!("{}{}", name(c), s.cards[c as usize].tapped)).collect());
        if !self.quiet() {
            b.push_str(self.kind().unwrap_or(""));
            let mut last: Vec<&Value> = vec![];
            let mut cur = &self.path;
            while let (Some(l), true) = (cur, last.len() < 3) {
                last.push(&l.entry["keys"]);
                cur = &l.prev;
            }
            last.extend(sp.prev_keys.iter().rev().take(3 - last.len()));
            for k in last {
                b.push_str(&k.to_string());
            }
        }
        let mut h = Blake2bVar::new(16).unwrap();
        h.update(b.as_bytes());
        let mut out = [0u8; 16];
        h.finalize_variable(&mut out).unwrap();
        out
    }

    /// 試す手の候補（良さそうな順。turn._rank と turn.candidates）
    fn candidates(&self, sp: &Spec) -> Vec<Vec<i64>> {
        let (d, os) = opts(&self.eng);
        let kind = d["kind"].as_str().unwrap_or("");
        let cost = |o: &Value| -> i64 {
            o["cid"].as_i64().map_or(0, |c| {
                let cd = &self.eng.rules.cards[&self.eng.s.cards[c as usize].defn];
                match o["face"].as_i64() {
                    Some(f) if !cd.faces.is_empty() => cd.faces[f as usize].cost,
                    _ => cd.cost,
                }
            })
        };
        let me = d["player"].as_i64().unwrap_or(0) as usize;
        let mana = self.eng.s.zones["mana"][me].len() as i64;
        let rank = |o: &Value| -> (i64, i64) {
            let k = key_of(o);
            match kind {
                "charge" if k == "pass" => (if mana >= sp.weights.max_mana { 0 } else { 2 }, 0),
                "charge" => (1, -cost(o)),
                "main" if k == "pass" => (1, 0),
                "main" => (0, -cost(o)),
                "attack" if k == "pass" => (2, 0),
                "attack" => ((o["target"] != "player") as i64, 0),
                "yes_no" => ((k != "yes") as i64, 0),
                _ => (matches!(k, "pass" | "decline" | "no" | "no_block") as i64, 0),
            }
        };
        let mut order: Vec<usize> = (0..os.len()).collect();
        order.sort_by_cached_key(|&i| rank(&os[i]));
        let (mn, mx) = (d["min"].as_i64().unwrap_or(0), d["max"].as_i64().unwrap_or(0));
        let mut out: Vec<Vec<i64>> = vec![];
        if mn == 1 && mx == 1 {
            let mut seen: HashSet<(&str, Option<(String, Vec<String>)>)> = HashSet::new();
            for i in order {
                let o = &os[i];
                let sig = o["cid"].as_i64().filter(|_| o["name"] == "?").map(|c| self.eng.card_sig(c));
                if seen.insert((key_of(o), sig)) {
                    out.push(vec![i as i64]);
                }
            }
            if kind == "pay_mana" {
                out.truncate(2);
            }
            return out;
        }
        let mut seen: HashSet<Vec<&str>> = HashSet::new();
        for n in (mn.max(0)..=mx).rev() {
            let n = n as usize;
            if n > order.len() {
                continue;
            }
            let mut ix: Vec<usize> = (0..n).collect(); // itertools.combinations と同じ順
            loop {
                let mut sig: Vec<&str> = ix.iter().map(|&j| key_of(&os[order[j]])).collect();
                sig.sort_unstable();
                if seen.insert(sig) {
                    out.push(ix.iter().map(|&j| order[j] as i64).collect());
                    if out.len() >= sp.max_cands {
                        return out;
                    }
                }
                let Some(i) = (0..n).rev().find(|&i| ix[i] != i + order.len() - n) else { break };
                ix[i] += 1;
                for j in i + 1..n {
                    ix[j] = ix[j - 1] + 1;
                }
            }
        }
        out
    }
}

enum Child {
    Met(Node),
    Over,
    Open(Node, f64, f64), // 点数, 充足率
}

fn expand(cur: Arc<Node>, sp: &Spec) -> R<Vec<Child>> {
    let cands = cur.candidates(sp);
    let n = cands.len();
    let mut parent = Some(cur);
    let mut out = Vec::with_capacity(n);
    for (i, ch) in cands.into_iter().enumerate() {
        let copy = |p: &Node| Node { eng: p.eng.clone(), path: p.path.clone(), live: false };
        // 最後の子は、他で使っていなければ親の局面をそのまま使う（複製を1回減らす）
        let mut c = if i + 1 == n {
            Arc::try_unwrap(parent.take().unwrap()).unwrap_or_else(|p| copy(&p))
        } else {
            copy(parent.as_ref().unwrap())
        };
        play(&mut c.eng, &mut c.path, ch)?;
        c.settle(sp)?;
        let (ok, fr) = c.goal(sp);
        out.push(if c.met(sp, ok) {
            Child::Met(c)
        } else if c.eng.s.result.is_some() {
            Child::Over
        } else {
            let sc = c.priority(sp) + sp.goal_w * fr;
            Child::Open(c, sc, fr)
        });
    }
    Ok(out)
}

/// 層ごとの幅固定ビーム。DMSIM_THREADS 本で層の局面を並べて展開し、結果は元の順にまとめる（本数によらず同じ）
pub fn reach_beam(root: &Engine, sp: &Spec) -> R<Out> {
    let mut eng = root.clone();
    eng.log = vec![];
    let mut first = Node { eng, path: None, live: false };
    first.settle(sp)?;
    let fin = |n: &Node, nodes: i64| Out { reached: true, nodes, best_fraction: 1.0, fin: Some((n.eng.clone(), log_json(&n.path))), best: None };
    if first.met(sp, first.goal(sp).0) {
        return Ok(fin(&first, 0));
    }
    let threads = crate::batch_threads().max(1);
    let chunk = if threads == 1 { 1 } else { threads * 4 };
    let (mut nodes, mut best_fr) = (0i64, 0f64);
    let mut best: Option<(f64, Arc<Node>)> = None;
    let mut seen: HashSet<[u8; 16]> = HashSet::new();
    let mut layer = vec![Arc::new(first)];
    for _ in 0..sp.max_depth {
        let mut nxt: Vec<(f64, Arc<Node>)> = vec![]; // 点数の降順（同点は作った順）で上位 width 件
        let mut it = layer.into_iter().filter(|n| n.live);
        loop {
            let part: Vec<Arc<Node>> = it.by_ref().take(chunk).collect();
            if part.is_empty() {
                break;
            }
            let keys = crate::par_map(part.len(), |i| part[i].key(sp));
            let todo: Vec<std::sync::Mutex<Option<Arc<Node>>>> = part.into_iter().zip(keys).filter(|(_, k)| seen.insert(*k))
                .map(|(n, _)| std::sync::Mutex::new(Some(n))).collect();
            for r in crate::par_map(todo.len(), |i| expand(todo[i].lock().unwrap().take().unwrap(), sp)) {
                for c in r? {
                    nodes += 1;
                    match c {
                        Child::Met(n) => return Ok(fin(&n, nodes)),
                        Child::Over => {}
                        Child::Open(n, sc, fr) => {
                            best_fr = best_fr.max(fr);
                            let better = best.as_ref().map_or(true, |b| sc > b.0);
                            let at = nxt.partition_point(|x| x.0 >= sc);
                            if at >= sp.width && !better {
                                continue;
                            }
                            let n = Arc::new(n);
                            if at < sp.width {
                                nxt.insert(at, (sc, n.clone()));
                                nxt.truncate(sp.width);
                            }
                            if better {
                                best = Some((sc, n));
                            }
                        }
                    }
                }
            }
        }
        if nxt.is_empty() {
            break;
        }
        layer = nxt.into_iter().map(|x| x.1).collect();
    }
    Ok(Out { reached: false, nodes, best_fraction: best_fr, fin: None, best: best.map(|(s, n)| (s, n.eng.clone(), log_json(&n.path))) })
}
