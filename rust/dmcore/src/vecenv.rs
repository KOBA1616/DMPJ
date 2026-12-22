//! 多数の局を同時に持ち、「次の判断が来るまで進める → 全局ぶんの特徴を1つの配列で返す → 選んだ手をまとめて受け取る」を
//! くり返すための入口。推論を Python 側（GPU の Transformer など）でまとめて行う学習に使う。
//! 局どうしは独立で、乱数は局面が持つため、並べ方やスレッド数を変えても各局の中身は変わらない。
use crate::engine::{EngErr, Engine};
use crate::model::{encode_options, encode_state, EncOpts, EncState, Vocab};
use crate::rules::Rules;
use crate::state::GameState;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyDict};
use crate::json;
use crate::val::Value;
use std::collections::VecDeque;
use std::sync::Arc;

struct Slot {
    id: i64, // 通し番号（投入順）
    eng: Engine,
    decisions: i64,
    obs: Option<(i64, EncState, EncOpts)>, // 今待っている判断（選ぶ側、局面の特徴、選択肢の特徴）
    done: Option<Value>,
}

impl Slot {
    /// 次の判断か終局まで進める
    fn run(&mut self, vocab: &Vocab, max_decisions: i64) {
        self.obs = None;
        if self.decisions >= max_decisions {
            // 同じ所を回り続ける局の打ち切り（勝者なし）
            self.done = Some(json!({"game": self.id, "winner": null, "turn": self.eng.s.turn, "decisions": self.decisions, "truncated": true}));
            return;
        }
        match self.eng.advance() {
            Ok(Some(d)) => {
                let p = d["player"].as_i64().unwrap_or(0);
                self.obs = Some((p, encode_state(&self.eng.s, p, vocab), encode_options(&self.eng.s, &d, vocab)));
            }
            Ok(None) => {
                let r = self.eng.s.result.clone().unwrap_or(Value::Null);
                self.done = Some(json!({"game": self.id, "winner": r["winner"], "turn": r["turn"], "decisions": self.decisions}));
            }
            Err(e) => self.done = Some(json!({"game": self.id, "error": format!("{e:?}"), "decisions": self.decisions})),
        }
    }
}

#[pyclass(name = "VecEnv")]
pub struct VecEnv {
    rules: Arc<Rules>,
    vocab: Vocab,
    slots: Vec<Option<Slot>>,
    queue: VecDeque<GameState>,
    next_id: i64,
    results: Vec<Value>,
    max_decisions: i64,
}

impl VecEnv {
    /// 終わった局を片付け、待ち行列の局面を空きに入れて、判断待ちになるまで進める
    fn refill(&mut self) {
        loop {
            let mut fresh = vec![]; // 今回あらたに始めた枠
            for i in 0..self.slots.len() {
                if let Some(r) = self.slots[i].as_mut().and_then(|s| s.done.take()) {
                    self.results.push(r);
                    self.slots[i] = None;
                }
                if self.slots[i].is_none() {
                    if let Some(st) = self.queue.pop_front() {
                        let id = self.next_id;
                        self.next_id += 1;
                        match Engine::new(st, self.rules.clone()) {
                            Ok(eng) => {
                                self.slots[i] = Some(Slot { id, eng, decisions: 0, obs: None, done: None });
                                fresh.push(i);
                            }
                            Err(e) => self.results.push(json!({"game": id, "error": format!("{e:?}"), "decisions": 0})),
                        }
                    }
                }
            }
            if fresh.is_empty() {
                if self.queue.is_empty() || self.slots.iter().all(|s| s.is_some()) {
                    return;
                }
                continue; // 開けない局面が続いた。残りの局面で枠を埋め直す
            }
            let (vocab, cap) = (&self.vocab, self.max_decisions);
            for_each_par(&mut self.slots, |s| {
                if let Some(s) = s {
                    if s.obs.is_none() && s.done.is_none() {
                        s.run(vocab, cap);
                    }
                }
            });
        }
    }
}

/// 枠を連続した塊に分け、DMSIM_THREADS 本のスレッドで処理する
fn for_each_par<T: Send>(xs: &mut [T], f: impl Fn(&mut T) + Sync) {
    let threads = crate::batch_threads().min(xs.len()).max(1);
    if threads == 1 {
        xs.iter_mut().for_each(f);
        return;
    }
    // 重い局が片寄らないよう、細かい塊を空いたスレッドが順に取る
    let size = xs.len().div_ceil(threads * 8);
    let work = std::sync::Mutex::new(xs.chunks_mut(size));
    std::thread::scope(|sc| {
        for _ in 0..threads {
            sc.spawn(|| loop {
                let chunk = work.lock().unwrap().next();
                match chunk {
                    Some(c) => c.iter_mut().for_each(&f),
                    None => return,
                }
            });
        }
    });
}

fn bytes_of<T: Copy>(v: &[T]) -> &[u8] {
    // SAFETY: i32 / f32 の並びをそのままのバイト列として読むだけ
    unsafe { std::slice::from_raw_parts(v.as_ptr() as *const u8, std::mem::size_of_val(v)) }
}

#[pymethods]
impl VecEnv {
    /// slots: 同時に進める局数。max_decisions: 1局の判断がこの数に達したら勝者なしで打ち切る
    #[new]
    #[pyo3(signature = (rules_json, vocab_json, slots, max_decisions = 2000))]
    fn new(rules_json: &str, vocab_json: &str, slots: usize, max_decisions: i64) -> PyResult<VecEnv> {
        let bad = |e: serde_json::Error| PyValueError::new_err(e.to_string());
        let rules: Rules = serde_json::from_str(rules_json).map_err(bad)?;
        let defns: Vec<String> = serde_json::from_str(vocab_json).map_err(bad)?;
        let vocab = Vocab::build(&rules, &defns);
        Ok(VecEnv { rules: Arc::new(rules), vocab, slots: (0..slots).map(|_| None).collect(), queue: VecDeque::new(), next_id: 0, results: vec![], max_decisions })
    }
    /// 初期局面（JSON 文字列の配列）を待ち行列に足す。空いた枠へ順に入る
    fn push(&mut self, py: Python<'_>, states: Vec<String>) -> PyResult<()> {
        py.allow_threads(|| {
            for s in &states {
                self.queue.push_back(serde_json::from_str(s).map_err(|e| e.to_string())?);
            }
            self.refill();
            Ok(())
        }).map_err(|e: String| PyValueError::new_err(e))
    }
    /// 待ち行列に残っている局面の数
    fn queued(&self) -> usize {
        self.queue.len()
    }
    /// 判断を待っている全局の特徴。生のバイト列で返す（numpy.frombuffer で複製なしに読める）。
    /// n: 局数、t/o: 詰め物込みのトークン数と選択肢数、meta: i32[n,7] = 枠, 局番号, 選ぶ側, トークン数, 選択肢数, min, max
    fn observe<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let live: Vec<(usize, i64, &(i64, EncState, EncOpts))> = self.slots.iter().enumerate()
            .filter_map(|(i, s)| s.as_ref().and_then(|s| s.obs.as_ref().map(|o| (i, s.id, o)))).collect();
        let n = live.len();
        let t = live.iter().map(|x| x.2.1.tok_defn.len()).max().unwrap_or(0);
        let o = live.iter().map(|x| x.2.2.opt_defn.len()).max().unwrap_or(0);
        let mut meta = Vec::with_capacity(n * 7);
        let mut tok_defn = vec![0i32; n * t];
        let mut tok_zone = vec![0i32; n * t];
        let mut tok_num = vec![0f32; n * t * 8];
        let mut glob = Vec::with_capacity(n * 12);
        let mut opt_defn = vec![0i32; n * o];
        let mut opt_num = vec![0f32; n * o * 6];
        for (g, (slot, id, (p, st, op))) in live.iter().enumerate() {
            meta.extend([*slot as i32, *id as i32, *p as i32, st.tok_defn.len() as i32, op.opt_defn.len() as i32, op.min as i32, op.max as i32]);
            for (k, v) in st.tok_defn.iter().enumerate() {
                tok_defn[g * t + k] = *v as i32;
                tok_zone[g * t + k] = st.tok_zone[k] as i32;
                tok_num[(g * t + k) * 8..(g * t + k + 1) * 8].copy_from_slice(&st.tok_num[k]);
            }
            glob.extend_from_slice(&st.glob);
            for (k, v) in op.opt_defn.iter().enumerate() {
                opt_defn[g * o + k] = *v as i32;
                opt_num[(g * o + k) * 6..(g * o + k + 1) * 6].copy_from_slice(&op.opt_num[k]);
            }
        }
        let d = PyDict::new(py);
        d.set_item("n", n)?;
        d.set_item("t", t)?;
        d.set_item("o", o)?;
        d.set_item("meta", PyBytes::new(py, bytes_of(&meta)))?;
        d.set_item("tok_defn", PyBytes::new(py, bytes_of(&tok_defn)))?;
        d.set_item("tok_zone", PyBytes::new(py, bytes_of(&tok_zone)))?;
        d.set_item("tok_num", PyBytes::new(py, bytes_of(&tok_num)))?;
        d.set_item("glob", PyBytes::new(py, bytes_of(&glob)))?;
        d.set_item("opt_defn", PyBytes::new(py, bytes_of(&opt_defn)))?;
        d.set_item("opt_num", PyBytes::new(py, bytes_of(&opt_num)))?;
        Ok(d)
    }
    /// 判断待ちの各局へ手を渡して、次の判断まで進める。choices は observe の並びと同じ順の、選んだ選択肢の番号の列
    fn step(&mut self, py: Python<'_>, choices: Vec<Vec<i64>>) -> PyResult<()> {
        let waiting = self.slots.iter().filter(|s| s.as_ref().map_or(false, |s| s.obs.is_some())).count();
        if choices.len() != waiting {
            return Err(PyValueError::new_err(format!("choices は {} 局ぶん必要（{} 局ぶん来た）", waiting, choices.len())));
        }
        py.allow_threads(|| {
            let (vocab, cap) = (&self.vocab, self.max_decisions);
            let mut it = choices.into_iter();
            let mut work: Vec<(&mut Slot, Vec<i64>)> = self.slots.iter_mut().flatten().filter(|s| s.obs.is_some())
                .map(|s| (s, it.next().unwrap())).collect();
            for_each_par(&mut work, |(s, c)| {
                match s.eng.answer(std::mem::take(c)) {
                    Ok(()) => {
                        s.decisions += 1;
                        s.eng.log.clear();   // 記録は溜めない（多数の局を長く回すため）
                        s.run(vocab, cap);
                    }
                    Err(EngErr::Illegal(m)) | Err(EngErr::Unsupported(m)) => {
                        s.obs = None;
                        s.done = Some(json!({"game": s.id, "error": m, "decisions": s.decisions}));
                    }
                }
            });
            self.refill();
        });
        Ok(())
    }
    /// 終わった局の結果（JSON 配列の文字列）を取り出す。game は push した順の番号
    fn take_results(&mut self) -> String {
        Value::Array(std::mem::take(&mut self.results)).to_string()
    }
}
