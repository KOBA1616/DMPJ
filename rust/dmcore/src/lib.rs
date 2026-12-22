//! DMSIM コア（Rust 試作）。Python 版との境界は「状態そのもの」: State は Rust 側が持ち、
//! Python からは clone / digest / to_json / from_json と、準備（new_game）だけを呼ぶ。
mod engine;
mod model;
mod rules;
mod setup;
mod state;
mod search;
mod vecenv;

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;
use state::GameState;

/// 小さな JSON の確保と解放が多いので、汎用の malloc より速い割り当て器を使う（結果には影響しない）
#[cfg(feature = "fast-alloc")]
#[global_allocator]
static GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;

#[pyclass(name = "State")]
#[derive(Clone)]
struct PyState {
    s: GameState,
}

#[pymethods]
impl PyState {
    #[staticmethod]
    fn from_json(text: &str) -> PyResult<PyState> {
        serde_json::from_str::<GameState>(text).map(|s| PyState { s }).map_err(|e| PyValueError::new_err(e.to_string()))
    }
    #[staticmethod]
    fn new_game(spec_json: &str) -> PyResult<PyState> {
        let spec: setup::NewGameSpec = serde_json::from_str(spec_json).map_err(|e| PyValueError::new_err(e.to_string()))?;
        Ok(PyState { s: setup::new_game(&spec) })
    }
    fn clone(&self) -> PyState {
        self.clone_state()
    }
    fn digest(&self) -> String {
        self.s.digest()
    }
    fn to_json(&self) -> String {
        self.s.to_json()
    }
    fn rng_next(&mut self) -> u64 {
        self.s.rng_next()
    }
}

impl PyState {
    fn clone_state(&self) -> PyState {
        PyState { s: self.s.clone() }
    }
}

pyo3::create_exception!(dmcore, Unsupported, pyo3::exceptions::PyException);

fn conv(e: engine::EngErr) -> PyErr {
    match e {
        engine::EngErr::Unsupported(m) => Unsupported::new_err(m),
        engine::EngErr::Illegal(m) => PyValueError::new_err(m),
    }
}

#[pyclass(name = "Engine")]
#[derive(Clone)]
struct PyEngine {
    e: engine::Engine,
}

#[pymethods]
impl PyEngine {
    /// state_json: 初期状態、rules_json: Python 側 rules_bundle の出力
    #[staticmethod]
    fn open(state_json: &str, rules_json: &str) -> PyResult<PyEngine> {
        let s: GameState = serde_json::from_str(state_json).map_err(|e| PyValueError::new_err(e.to_string()))?;
        let r: rules::Rules = serde_json::from_str(rules_json).map_err(|e| PyValueError::new_err(e.to_string()))?;
        Ok(PyEngine { e: engine::Engine::new(s, std::sync::Arc::new(r)).map_err(conv)? })
    }
    /// 次の判断（JSON 文字列）を返す。勝敗が付いていれば None。
    fn advance(&mut self) -> PyResult<Option<String>> {
        Ok(self.e.advance().map_err(conv)?.map(|v| v.to_string()))
    }
    fn answer(&mut self, choice: Vec<i64>) -> PyResult<()> {
        self.e.answer(choice).map_err(conv)
    }
    /// 速度測定・探索の内側向け: 組み込み方策で終局（または未移植）まで進める。mode: "first" | "pass"（最後の選択肢=パス）
    fn run(&mut self, mode: &str) -> PyResult<i64> {
        let mut n = 0;
        while let Some(d) = self.e.advance().map_err(conv)? {
            let len = d["options"].as_array().map_or(1, |a| a.len()) as i64;
            let i = if mode == "pass" { len - 1 } else { 0 };
            self.e.answer(vec![i]).map_err(conv)?;
            n += 1;
        }
        Ok(n)
    }
    /// 規則はそのまま共有して、状態だけ差し替えた新しいエンジン（決定化の注入用。規則の JSON を読み直さない）
    fn with_state(&self, state_json: &str) -> PyResult<PyEngine> {
        let s: GameState = serde_json::from_str(state_json).map_err(|e| PyValueError::new_err(e.to_string()))?;
        Ok(PyEngine { e: engine::Engine::new(s, self.e.rules.clone()).map_err(conv)? })
    }
    fn fork(&self) -> PyEngine {
        self.clone()
    }
    fn digest(&self) -> String {
        self.e.s.digest()
    }
    fn to_json(&self) -> String {
        self.e.s.to_json()
    }
    fn result(&self) -> Option<String> {
        self.e.s.result.as_ref().map(|v| v.to_string())
    }
    /// 最後の決定の記録（answer の直後に Python 側の log へ足す）
    fn last_log(&self) -> Option<String> {
        self.e.log.last().map(|v| v.to_string())
    }
    fn log_len(&self) -> usize {
        self.e.log.len()
    }
    /// よく読む小さな値（状態全体の変換を避ける）: (active, turn, first_player, step)
    fn quick(&self) -> (i64, i64, i64, String) {
        (self.e.s.active, self.e.s.turn, self.e.s.first_player, self.e.s.step.clone())
    }
    /// 探索の打ち切り（勝者なしの結果を書く）
    fn set_result(&mut self, js: &str) -> PyResult<()> {
        self.e.s.result = Some(serde_json::from_str(js).map_err(|e| PyValueError::new_err(e.to_string()))?);
        Ok(())
    }
    fn eval_feats(&self, me: i64) -> Vec<i64> {
        self.e.eval_feats(me)
    }
    fn zone_ids(&self, z: &str, owner: i64) -> Vec<i64> {
        self.e.zone_ids(z, owner)
    }
    fn card_sig(&self, cid: i64) -> (String, Vec<String>) {
        self.e.card_sig(cid)
    }
    fn zone_names(&self, z: &str, owner: i64, top: bool) -> Vec<String> {
        self.e.zone_names(z, owner, top)
    }
    fn skel_raw(&self) -> String {
        self.e.skel_raw().to_string()
    }
    /// M への到達探索（層ごとの幅固定ビーム）。引数と戻りは search::reach_beam を参照。未移植の語彙に当たったら例外（呼び出し側が Python でやり直す）
    fn reach_beam(&self, py: Python<'_>, spec: &str) -> PyResult<(bool, i64, f64, Option<(PyEngine, String)>, Option<(f64, PyEngine, String)>)> {
        let spec: search::Spec = serde_json::from_str(spec).map_err(|e| PyValueError::new_err(e.to_string()))?;
        let r = py.allow_threads(|| search::reach_beam(&self.e, &spec)).map_err(conv)?;
        Ok((r.reached, r.nodes, r.best_fraction, r.fin.map(|(e, l)| (PyEngine { e }, l)), r.best.map(|(s, e, l)| (s, PyEngine { e }, l))))
    }
    fn log(&self) -> String {
        serde_json::Value::Array(self.e.log.clone()).to_string()
    }
}

/// バッチ実行用の簡易 RNG（xorshift64*）。方策の乱択専用で、対戦内部の乱数（状態の rng）とは別。
pub(crate) struct BatchRng(pub u64);

impl BatchRng {
    pub(crate) fn next(&mut self) -> u64 {
        let mut x = self.0;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.0 = x;
        x.wrapping_mul(0x2545F4914F6CDD1D)
    }
    fn below(&mut self, n: u64) -> u64 {
        if n <= 1 { 0 } else { self.next() % n }
    }
}

/// 一括実行で使うスレッド数。環境変数 DMSIM_THREADS（既定 1、0 は使える全コア）。
pub(crate) fn batch_threads() -> usize {
    match std::env::var("DMSIM_THREADS").ok().and_then(|v| v.trim().parse::<usize>().ok()) {
        Some(0) => std::thread::available_parallelism().map_or(1, |n| n.get()),
        Some(n) => n,
        None => 1,
    }
}

/// 0..n の局を複数スレッドで進め、結果を局の番号順に返す。局ごとの乱数の種は番号だけで決まるので、
/// スレッド数を変えても結果は同じ。長さの違う局が片寄らないよう、空いたスレッドが次の番号を取る。
pub(crate) fn par_map<T: Send>(n: usize, f: impl Fn(usize) -> T + Sync) -> Vec<T> {
    let threads = batch_threads().min(n).max(1);
    if threads == 1 {
        return (0..n).map(f).collect();
    }
    let next = std::sync::atomic::AtomicUsize::new(0);
    let mut parts: Vec<(usize, T)> = std::thread::scope(|sc| {
        let hs: Vec<_> = (0..threads).map(|_| sc.spawn(|| {
            let mut out = vec![];
            loop {
                let i = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                if i >= n {
                    return out;
                }
                out.push((i, f(i)));
            }
        })).collect();
        hs.into_iter().flat_map(|h| h.join().expect("batch worker")).collect()
    });
    parts.sort_by_key(|x| x.0);
    parts.into_iter().map(|x| x.1).collect()
}

/// 組み込み方策で1つの決定に答える。policy: "first"（最小数を先頭から）| "random"（一様乱択、Python の random_policy と同じ分布）
pub(crate) fn batch_answer(d: &serde_json::Value, policy: &str, rng: &mut BatchRng) -> Vec<i64> {
    let n = d["options"].as_array().map_or(0, |a| a.len()) as i64;
    let min = d["min"].as_i64().unwrap_or(1).clamp(0, n);
    let max = d["max"].as_i64().unwrap_or(min).clamp(min, n);
    if policy == "random" {
        let k = min + rng.below((max - min + 1) as u64) as i64;
        let mut idx: Vec<i64> = (0..n).collect();
        for i in 0..k as usize {
            let j = i + rng.below((n as usize - i) as u64) as usize;
            idx.swap(i, j);
        }
        idx.truncate(k as usize);
        idx
    } else {
        (0..min).collect()
    }
}

/// 複数局を Rust 内部で一括実行する（Phase 3: バッチ並行API）。
/// rules_json は1回だけパースし、局ごとに状態だけ差し替える。決定ごとの Python 往復は無い。
/// 環境変数 DMSIM_THREADS で並べる数を選べる（結果は変わらない）。run_batch_model / run_batch2 も同じ。
/// 戻り: JSON 配列。各要素は {winner, turn, decisions} または {error}。
#[pyfunction]
fn run_batch(py: Python<'_>, rules_json: &str, states_json: &str, policy: &str, seed: u64) -> PyResult<String> {
    let rules_s = rules_json.to_string();
    let states_s = states_json.to_string();
    let policy_s = policy.to_string();
    let out = py.allow_threads(move || -> Result<String, String> {
        let r: rules::Rules = serde_json::from_str(&rules_s).map_err(|e| e.to_string())?;
        let rules = std::sync::Arc::new(r);
        let states: Vec<String> = serde_json::from_str(&states_s).map_err(|e| e.to_string())?;
        let results: Vec<serde_json::Value> = par_map(states.len(), |i| {
            let sj = &states[i];
            let mut rng = BatchRng((seed ^ (i as u64).wrapping_mul(0x9E3779B97F4A7C15)) | 1);
            let one = (|| -> Result<serde_json::Value, engine::EngErr> {
                let s: GameState = serde_json::from_str(sj).map_err(|e| engine::EngErr::Illegal(e.to_string()))?;
                let mut e = engine::Engine::new(s, rules.clone())?;
                let mut decisions: i64 = 0;
                while let Some(d) = e.advance()? {
                    if decisions >= 100_000 {
                        return Err(engine::EngErr::Illegal("decision limit".into()));
                    }
                    let ans = batch_answer(&d, &policy_s, &mut rng);
                    e.answer(ans)?;
                    decisions += 1;
                }
                let res = e.s.result.clone().unwrap_or(serde_json::Value::Null);
                Ok(serde_json::json!({
                    "winner": res["winner"].clone(),
                    "turn": res["turn"].clone(),
                    "decisions": decisions,
                }))
            })();
            match one {
                Ok(v) => v,
                Err(e) => serde_json::json!({"error": format!("{e:?}")}),
            }
        });
        Ok(serde_json::Value::Array(results).to_string())
    });
    out.map_err(PyValueError::new_err)
}

/// 局ごとのメタ情報と軌跡を、局の番号順に1本へつなぐ
fn join_games(games: Vec<(serde_json::Value, Vec<u8>)>) -> (String, Vec<u8>) {
    let mut buf = Vec::with_capacity(games.iter().map(|g| g.1.len()).sum());
    let mut meta = Vec::with_capacity(games.len());
    for (m, b) in games {
        meta.push(m);
        buf.extend_from_slice(&b);
    }
    (serde_json::Value::Array(meta).to_string(), buf)
}

/// Phase 7: エンコードのパリティ確認用（1局面分の特徴を JSON で返す）。
#[pyfunction]
fn encode_state_features(rules_json: &str, state_json: &str, player: i64, vocab_json: &str) -> PyResult<String> {
    let r: rules::Rules = serde_json::from_str(rules_json).map_err(|e| PyValueError::new_err(e.to_string()))?;
    let s: GameState = serde_json::from_str(state_json).map_err(|e| PyValueError::new_err(e.to_string()))?;
    let defns: Vec<String> = serde_json::from_str(vocab_json).map_err(|e| PyValueError::new_err(e.to_string()))?;
    let vocab = model::Vocab::build(&r, &defns);
    Ok(model::state_json(&model::encode_state(&s, player, &vocab)).to_string())
}

/// Phase 7: 選択肢エンコードのパリティ確認用。
#[pyfunction]
fn encode_options_features(rules_json: &str, state_json: &str, decision_json: &str, vocab_json: &str) -> PyResult<String> {
    let r: rules::Rules = serde_json::from_str(rules_json).map_err(|e| PyValueError::new_err(e.to_string()))?;
    let s: GameState = serde_json::from_str(state_json).map_err(|e| PyValueError::new_err(e.to_string()))?;
    let d: serde_json::Value = serde_json::from_str(decision_json).map_err(|e| PyValueError::new_err(e.to_string()))?;
    let defns: Vec<String> = serde_json::from_str(vocab_json).map_err(|e| PyValueError::new_err(e.to_string()))?;
    let vocab = model::Vocab::build(&r, &defns);
    Ok(model::opts_json(&model::encode_options(&s, &d, &vocab)).to_string())
}

/// Phase 7: モデル方策で複数局を一括実行し、学習用の軌跡まで返す。
/// weights_json は dmsim.ai.model.Model のパラメータ（tolist した dict）。
/// 戻り: 単一バイト列 [u32 メタJSON長][メタJSON][軌跡バイナリ]。軌跡の並びは
/// model.rs の run_game_model のコメント参照（JSON 化すると律速になるため）。
#[pyfunction]
fn run_batch_model(py: Python<'_>, rules_json: &str, states_json: &str, weights_json: &str, vocab_json: &str, seed: u64) -> PyResult<Py<PyBytes>> {
    let rules_s = rules_json.to_string();
    let states_s = states_json.to_string();
    let weights_s = weights_json.to_string();
    let vocab_s = vocab_json.to_string();
    let out = py.allow_threads(move || -> Result<(String, Vec<u8>), String> {
        let r: rules::Rules = serde_json::from_str(&rules_s).map_err(|e| e.to_string())?;
        let rules = std::sync::Arc::new(r);
        let defns: Vec<String> = serde_json::from_str(&vocab_s).map_err(|e| e.to_string())?;
        let vocab = model::Vocab::build(&rules, &defns);
        let wv: serde_json::Value = serde_json::from_str(&weights_s).map_err(|e| e.to_string())?;
        let w = model::Weights::from_json(&wv);
        let states: Vec<String> = serde_json::from_str(&states_s).map_err(|e| e.to_string())?;
        let games: Vec<(serde_json::Value, Vec<u8>)> = par_map(states.len(), |i| {
            let sj = &states[i];
            let mut buf: Vec<u8> = Vec::new();
            let one = (|| -> Result<serde_json::Value, engine::EngErr> {
                let s: GameState = serde_json::from_str(sj).map_err(|e| engine::EngErr::Illegal(e.to_string()))?;
                let mut e = engine::Engine::new(s, rules.clone())?;
                Ok(model::run_game_model(&mut e, &w, &vocab,
                    seed ^ (i as u64).wrapping_mul(0x9E3779B97F4A7C15), &mut buf))
            })();
            (match one {
                Ok(v) => v,
                Err(e) => serde_json::json!({"error": format!("{e:?}"), "traj": []}),
            }, buf)
        });
        Ok(join_games(games))
    });
    let (meta, buf) = out.map_err(PyValueError::new_err)?;
    let mut all = Vec::with_capacity(4 + meta.len() + buf.len());
    all.extend_from_slice(&(meta.len() as u32).to_le_bytes());
    all.extend_from_slice(meta.as_bytes());
    all.extend_from_slice(&buf);
    Ok(PyBytes::new(py, &all).unbind())
}

/// Phase 25: 座席ごとの方策指定＋観測ダイジェストつきバッチ実行。
/// seats_json: 局ごとの座席指定 [[{"kind":"first"|"random"} |
/// {"kind":"model","model":<models_json の添字>}] × 2]。
/// models_json: 重み JSON 文字列の配列（Model.p を tolist した dict）。
/// zones_json: ダイジェストのゾーン順（Python の rules.zones のキー順）。
/// observe が真なら、各決定への回答直後の状態ダイジェストを obs に付ける。
/// 戻りのバイナリ形式は run_batch_model と同じ（軌跡はモデル座席の決定だけ）。
#[pyfunction]
#[pyo3(signature = (rules_json, states_json, seats_json, models_json, vocab_json, zones_json, seed, observe))]
fn run_batch2(py: Python<'_>, rules_json: &str, states_json: &str, seats_json: &str, models_json: &str, vocab_json: &str, zones_json: &str, seed: u64, observe: bool) -> PyResult<Py<PyBytes>> {
    let rules_s = rules_json.to_string();
    let states_s = states_json.to_string();
    let seats_s = seats_json.to_string();
    let models_s = models_json.to_string();
    let vocab_s = vocab_json.to_string();
    let zones_s = zones_json.to_string();
    let out = py.allow_threads(move || -> Result<(String, Vec<u8>), String> {
        let r: rules::Rules = serde_json::from_str(&rules_s).map_err(|e| e.to_string())?;
        let rules = std::sync::Arc::new(r);
        let defns: Vec<String> = serde_json::from_str(&vocab_s).map_err(|e| e.to_string())?;
        let vocab = model::Vocab::build(&rules, &defns);
        let zones: Vec<String> = serde_json::from_str(&zones_s).map_err(|e| e.to_string())?;
        let model_strs: Vec<String> = serde_json::from_str(&models_s).map_err(|e| e.to_string())?;
        let mut weights: Vec<model::Weights> = Vec::with_capacity(model_strs.len());
        for ms in &model_strs {
            let wv: serde_json::Value = serde_json::from_str(ms).map_err(|e| e.to_string())?;
            weights.push(model::Weights::from_json(&wv));
        }
        let seats_v: Vec<Vec<serde_json::Value>> = serde_json::from_str(&seats_s).map_err(|e| e.to_string())?;
        let states: Vec<String> = serde_json::from_str(&states_s).map_err(|e| e.to_string())?;
        let games: Vec<(serde_json::Value, Vec<u8>)> = par_map(states.len(), |i| {
            let sj = &states[i];
            let mut buf: Vec<u8> = Vec::new();
            let one = (|| -> Result<serde_json::Value, engine::EngErr> {
                let s: GameState = serde_json::from_str(sj).map_err(|e| engine::EngErr::Illegal(e.to_string()))?;
                let mut e = engine::Engine::new(s, rules.clone())?;
                if seats_v[i].len() != 2 {
                    return Err(engine::EngErr::Illegal("seats must have 2 entries".into()));
                }
                let mut seats: Vec<model::Seat> = Vec::with_capacity(2);
                for spec in &seats_v[i] {
                    seats.push(match spec["kind"].as_str().unwrap_or("first") {
                        "random" => model::Seat::Random,
                        "model" => model::Seat::Model(&weights[spec["model"].as_u64().unwrap_or(0) as usize]),
                        _ => model::Seat::First,
                    });
                }
                Ok(model::run_game_seats(&mut e, &seats, &vocab,
                    seed ^ (i as u64).wrapping_mul(0x9E3779B97F4A7C15),
                    if observe { Some(zones.as_slice()) } else { None }, &mut buf))
            })();
            (match one {
                Ok(v) => v,
                Err(e) => serde_json::json!({"error": format!("{e:?}"), "traj": []}),
            }, buf)
        });
        Ok(join_games(games))
    });
    let (meta, buf) = out.map_err(PyValueError::new_err)?;
    let mut all = Vec::with_capacity(4 + meta.len() + buf.len());
    all.extend_from_slice(&(meta.len() as u32).to_le_bytes());
    all.extend_from_slice(meta.as_bytes());
    all.extend_from_slice(&buf);
    Ok(PyBytes::new(py, &all).unbind())
}

#[pymodule]
fn dmcore(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<PyState>()?;
    m.add_class::<PyEngine>()?;
    m.add_class::<vecenv::VecEnv>()?;
    m.add_function(wrap_pyfunction!(run_batch, m)?)?;
    m.add_function(wrap_pyfunction!(run_batch2, m)?)?;
    m.add_function(wrap_pyfunction!(encode_state_features, m)?)?;
    m.add_function(wrap_pyfunction!(encode_options_features, m)?)?;
    m.add_function(wrap_pyfunction!(run_batch_model, m)?)?;
    m.add("Unsupported", m.py().get_type::<Unsupported>())?;
    Ok(())
}
