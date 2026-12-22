//! エンジン（段階1）: タスクスタック・ターン進行（start / draw / charge / main の選択肢 / attack / end）・
//! イベント（draw / untap / move(マナチャージ) / turn_start / turn_end）・状況起因処理（デッキ切れ）。
//! Python 版 dmsim/engine/{core,turn,events}.py と同じ順序・同じ状態の書き換えを行う（digest が一致することが基準）。
//! 未移植の処理に当たったら Err(Unsupported) を返す。
use crate::rules::Rules;
use crate::state::GameState;
use crate::json;
use crate::val::{Map, Value};
use std::borrow::Cow;
use std::sync::Arc;

#[derive(Debug)]
pub enum EngErr {
    Unsupported(String),
    Illegal(String),
}
pub type R<T> = Result<T, EngErr>;

fn uns<T>(what: impl Into<String>) -> R<T> {
    Err(EngErr::Unsupported(what.into()))
}

/// 常在型の条件の入れ子の深さ（&self から増減する。PyO3 の型は Sync が要るので原子変数）
#[derive(Default)]
pub struct SDepth(std::sync::atomic::AtomicU32);
impl SDepth {
    pub fn get(&self) -> u32 { self.0.load(std::sync::atomic::Ordering::Relaxed) }
    pub fn set(&self, v: u32) { self.0.store(v, std::sync::atomic::Ordering::Relaxed) }
}
impl Clone for SDepth {
    fn clone(&self) -> Self { SDepth(std::sync::atomic::AtomicU32::new(self.get())) }
}

#[derive(Clone)]
pub struct Engine {
    pub s: GameState,
    pub rules: Arc<Rules>,
    defs: Arc<[Arc<crate::rules::CardDef>]>, // 札の番号ごとの定義（対局の間、札の定義名は変わらない）
    pub log: Vec<Value>,
    pub step_limit: i64,
    pub turn_limit: i64,
    /// 常在型の条件を評価中の深さ（Python の _in_static_cond。2段目からはフィルタが印刷の特性を見る）
    pub static_depth: SDepth,
    /// 特性を計算中の札（Python の _chars_busy。-1 は無し）。その札の常在型の条件が自身をフィルタで見る時は印刷の特性で見る
    pub chars_busy: SBusy,
    /// 直前に出した判断の選択肢（answer が渡し、同じ手続きの再入で使う。状態ではないので digest には入らない）
    last_opts: Option<Vec<Value>>,
}

pub struct SBusy(std::sync::atomic::AtomicI64);
impl Default for SBusy {
    fn default() -> Self { SBusy(std::sync::atomic::AtomicI64::new(-1)) }
}
impl SBusy {
    fn get(&self) -> i64 { self.0.load(std::sync::atomic::Ordering::Relaxed) }
    fn set(&self, v: i64) { self.0.store(v, std::sync::atomic::Ordering::Relaxed) }
}
impl Clone for SBusy {
    fn clone(&self) -> Self { SBusy(std::sync::atomic::AtomicI64::new(self.get())) }
}

enum Ask {
    Answer(Vec<usize>),
    Decision(Value),
}

impl Engine {
    pub fn new(s: GameState, rules: Arc<Rules>) -> R<Engine> {
        let mut defs = Vec::with_capacity(s.cards.len());
        for c in &s.cards {
            match rules.cards.get(&c.defn) {
                Some(d) if d.plain => defs.push(d.clone()),
                Some(_) => return uns(format!("card {} (plain でない)", c.defn)),
                None => return Err(EngErr::Illegal(format!("unknown card {}", c.defn))),
            }
        }
        Ok(Engine { s, rules, defs: defs.into(), log: vec![], step_limit: 20000, turn_limit: 80, static_depth: SDepth::default(), chars_busy: SBusy::default(), last_opts: None })
    }

    // ---- 基本の読み取り ----
    fn shared(&self, z: &str) -> bool {
        z != "hold" && self.rules.zone(z).shared
    }
    fn zl(&self, z: &str, p: i64) -> &Vec<i64> {
        &self.s.zones[z][if self.shared(z) { 0 } else { p as usize }]
    }
    /// 今使っている面の定義（Python の fdef(cid)。ツインパクトはバトルゾーン・保留中は面、他のゾーンでは両面を合わせた定義）
    fn def(&self, cid: i64) -> &crate::rules::CardDef {
        let c = &self.s.cards[cid as usize];
        let d = &self.defs[cid as usize];
        if c.face >= 0 && !d.faces.is_empty() { &d.faces[c.face as usize] } else { d }
    }
    /// 面を指定した定義（Python の fdef(cid, face)）
    fn fdef(&self, cid: i64, face: Option<i64>) -> &crate::rules::CardDef {
        match face {
            Some(f) => {
                let d = &self.defs[cid as usize];
                if d.faces.is_empty() { d } else { &d.faces[f as usize] }
            }
            None => self.def(cid),
        }
    }
    /// 面の一覧（面を持たない札は [None]）
    fn face_list(&self, cid: i64) -> Vec<Option<i64>> {
        let n = self.defs[cid as usize].faces.len();
        if n == 0 { vec![None] } else { (0..n as i64).map(Some).collect() }
    }
    /// 101.2: 禁止 → 許可 → 既定値。自分自身への常在型はバトルゾーンにある間だけ働く
    fn permits(&self, cid: i64, action: &str) -> bool {
        self.permits_face(cid, action, None)
    }
    /// 相手側のカード other に対して action できるか（Python の permits(cid, action, other)）。辞書形の禁止 {action, other} を見る
    fn permits_vs(&self, cid: i64, action: &str, other: i64) -> bool {
        if self.s.cards[cid as usize].zone == "bz" {
            for e in &self.def(cid).deny_x {
                if e["action"] == json!(action) && self.filter_ok(other, &e["other"]).unwrap_or(false) {
                    return false;
                }
            }
        }
        self.permits(cid, action)
    }
    /// 継続的効果が cid に及ぶか（Python の _ce_applies）。範囲固定は affected、dynamic は生成時にベイクした filter
    fn ce_applies(&self, ce: &Value, cid: i64) -> bool {
        if let Some(a) = ce["affected"].as_array() {
            return a.contains(&self.refv(cid));
        }
        let f = &ce["filter"];
        let c = &self.s.cards[cid as usize];
        if f["zone"].as_str() != Some(c.zone.as_str()) {
            return false;
        }
        if f["owner"] != "any" && f["owner"].as_i64() != Some(c.controller) {
            return false;
        }
        // Python は base=True（印刷の特性）で照合する
        self.static_depth.set(self.static_depth.get() + 2);
        let ok = self.filter_ok(cid, &f["filter"]).unwrap_or(false);
        self.static_depth.set(self.static_depth.get() - 2);
        ok
    }
    /// 条件を満たしている「条件つきの自分への禁止」（バトルゾーンにある間）
    fn cond_deny(&self, cid: i64, face: Option<i64>) -> Vec<String> {
        let d = self.fdef(cid, face);
        if d.deny_if.is_empty() || self.s.cards[cid as usize].zone != "bz" {
            return vec![];
        }
        let env = json!({"you": self.s.cards[cid as usize].controller, "self": self.refv(cid), "vars": {}});
        self.static_depth.set(self.static_depth.get() + 1);
        let busy0 = self.chars_busy.get();
        self.chars_busy.set(cid);   // 自身の特性の計算中（Python の _chars_busy）: 条件が自身を見る時は印刷の特性
        let out = d.deny_if.iter().filter(|(c, _)| self.eval_cond(c, &env).unwrap_or(false)).flat_map(|(_, l)| l.clone()).collect();
        self.chars_busy.set(busy0);
        self.static_depth.set(self.static_depth.get() - 1);
        out
    }
    /// 継続的効果の mod の allow / deny に action があるか
    fn ce_lists(&self, cid: i64, key: &str) -> Vec<String> {
        let mut out = vec![];
        for ce in &self.s.continuous {
            if let Some(l) = ce["mod"].get(key).and_then(|v| v.as_array()) {
                if self.ce_applies(ce, cid) {
                    out.extend(l.iter().filter_map(|x| x.as_str().map(String::from)));
                }
            }
        }
        out
    }
    /// 与えられたキーワード（継続的効果・常在型）が足す許可・禁止。重複する付与は1つにまとめる（Python の granted は集合）
    fn kw_lists(&self, cid: i64, key: &str) -> Vec<String> {
        if self.s.continuous.is_empty() && !self.rules.has_mods_out() {
            return vec![];
        }
        Self::kw_entries(&self.granted_kw(cid), key)
    }
    /// 付与されたキーワードが足す許可・禁止（speed_attacker / blocker / slayer / unblockable）
    fn kw_entries(kws: &[String], key: &str) -> Vec<String> {
        let mut out = vec![];
        for kw in kws {
            let (k, v) = match kw.as_str() {
                "speed_attacker" => ("allow", "attack_summoning_sick"),
                "blocker" => ("allow", "block"),
                "slayer" => ("allow", "slayer"),
                "unblockable" => ("deny", "be_blocked"),
                _ => continue,
            };
            if k == key {
                out.push(v.to_string());
            }
        }
        out
    }
    /// 常在型（他の札に及ぶもの）で与えられた許可・禁止の名前（バトルゾーンの発生源の mods_out）
    fn out_lists(&self, cid: i64, key: &str) -> Vec<String> {
        let mut out = vec![];
        for m in self.out_mods(cid) {
            if let Some(l) = m.get(key).and_then(|v| v.as_array()) {
                out.extend(l.iter().filter_map(|x| x.as_str().map(String::from)));
            }
        }
        out
    }
    /// 継続的効果で与えられた辞書形の許可（「タップしているクリーチャーを攻撃できる」の拡張。マッハファイター）
    fn ce_allow_dicts(&self, cid: i64) -> Vec<Value> {
        let mut out = vec![];
        for ce in &self.s.continuous {
            if let Some(l) = ce["mod"].get("allow").and_then(|v| v.as_array()) {
                if self.ce_applies(ce, cid) {
                    out.extend(l.iter().filter(|x| x.is_object()).cloned());
                }
            }
        }
        out
    }
    /// 辞書形の attack_creature 許可（印刷・継続的効果）
    fn attack_creature_allows(&self, cid: i64) -> Vec<Value> {
        let mut v: Vec<Value> = if self.s.cards[cid as usize].zone == "bz" { self.def(cid).allow_x.clone() } else { vec![] };
        v.extend(self.ce_allow_dicts(cid));
        v.into_iter().filter(|e| e["action"] == "attack_creature").collect()
    }
    fn permits_face(&self, cid: i64, action: &str, face: Option<i64>) -> bool {
        // 付与（継続的効果・他の札に及ぶ常在型・付与されたキーワード）は1回だけ集めて、禁止と許可の両方で使う
        let has_ce = face.is_none() && !self.s.continuous.is_empty();
        let outs = if face.is_none() { self.out_mods(cid) } else { vec![] };
        let gk = if face.is_none() { self.granted_kw_with(cid, &outs) } else { vec![] };
        let in_outs = |key: &str| outs.iter().any(|m| m.get(key).and_then(|v| v.as_array()).map_or(false, |l| l.iter().any(|x| x == action)));
        let in_gk = |key: &str| !gk.is_empty() && Self::kw_entries(&gk, key).iter().any(|x| x == action);
        // 101.2:「できない」は「できる」に勝つ
        if (has_ce && self.ce_lists(cid, "deny").iter().any(|x| x == action)) || in_outs("deny") || in_gk("deny") {
            return false;
        }
        if self.s.cards[cid as usize].zone == "shield" {
            // シールドゾーンで働く自身への許可（S・トリガー）
            if self.fdef(cid, face).shield_allow.iter().any(|x| x == action) {
                return true;
            }
            let d = self.fdef(cid, face);
            if action == "s_trigger" && !d.shield_allow_if.is_empty() {
                // 条件つきの付与（邪侵入: 自分のバトルゾーンに闇が2体以上なら S・トリガーを得る）。常在型の条件として評価する
                let env = json!({"you": self.s.cards[cid as usize].controller, "self": self.refv(cid), "vars": {}});
                self.static_depth.set(self.static_depth.get() + 1);
                let ok = d.shield_allow_if.iter().any(|c| self.eval_cond(c, &env).unwrap_or(false));
                self.static_depth.set(self.static_depth.get() - 1);
                if ok {
                    return true;
                }
            }
        }
        if self.s.cards[cid as usize].zone == "bz" {
            let d = self.fdef(cid, face);
            if d.deny.iter().any(|x| x == action) {
                return false;
            }
            if self.cond_deny(cid, face).iter().any(|x| x == action) {
                return false;
            }
            if d.allow.iter().any(|x| x == action) {
                return true;
            }
        }
        if (has_ce && self.ce_lists(cid, "allow").iter().any(|x| x == action)) || in_outs("allow") || in_gk("allow") {
            return true;
        }
        *self.rules.actions.get(action).unwrap_or(&false)
    }
    /// バトルゾーンにある間のブレイク数の候補（509.2c）。能力が無ければ [1]
    fn break_opts(&self, cid: i64) -> Vec<i64> {
        let mut v: Vec<i64> = self.def(cid).breaks.clone();
        v.extend(self.granted_breaks(cid));
        v.sort();
        v.dedup();
        if v.is_empty() { vec![1] } else { v }
    }
    /// 継続的効果・常在型で与えられたキーワード（印刷のキーワードに無いもの、名前順）。Python の chars の granted
    fn granted_kw(&self, cid: i64) -> Vec<String> {
        self.granted_kw_with(cid, &self.out_mods(cid))
    }
    /// out_mods を計算済みの時の版
    fn granted_kw_with(&self, cid: i64, outs: &[&Value]) -> Vec<String> {
        let mut out: Vec<String> = vec![];
        if outs.is_empty() && self.s.continuous.is_empty() {
            return out;
        }
        let d = self.def(cid);
        for ce in &self.s.continuous {
            if let Some(l) = ce["mod"].get("grant").and_then(|v| v.as_array()) {
                if self.ce_applies(ce, cid) {
                    out.extend(l.iter().filter_map(|x| x.as_str()).filter(|x| !d.keywords.iter().any(|k| k == x)).map(String::from));
                }
            }
        }
        for m in outs {
            if let Some(l) = m.get("grant").and_then(|v| v.as_array()) {
                out.extend(l.iter().filter_map(|x| x.as_str()).filter(|x| !d.keywords.iter().any(|k| k == x)).map(String::from));
            }
        }
        out.sort();
        out.dedup();
        out
    }
    /// 常在型の mod（Python の _chars_calc の mods のうち、条件つきの自分への付与と他の札に及ぶもの）。
    /// 自分への形は自身がバトルゾーンにある時だけ、他へ及ぶ形はバトルゾーンの発生源から affects で当たる札に働く
    fn out_mods(&self, cid: i64) -> Vec<&Value> {
        let mut out: Vec<&Value> = vec![];
        if !self.rules.has_mods_out() {
            return out;
        }
        let eval = |m: &Value, ctrl: i64, sref: &Value| -> bool {
            match m.get("if") {
                None => true,
                Some(c) => {
                    self.static_depth.set(self.static_depth.get() + 1);
                    let ok = self.eval_cond(c, &json!({"you": ctrl, "self": sref, "vars": {}})).unwrap_or(false);
                    self.static_depth.set(self.static_depth.get() - 1);
                    ok
                }
            }
        };
        if self.s.cards[cid as usize].zone == "bz" && !self.def(cid).mods_out.is_empty() {
            let me = self.refv(cid);
            let ctrl = self.s.cards[cid as usize].controller;
            for m in &self.def(cid).mods_out {
                if m["affects"] == "self" && eval(m, ctrl, &me) {
                    out.push(&m["mod"]);
                }
            }
        }
        for &src in &self.s.zones["bz"][0] {
            let k = &self.s.cards[src as usize];
            if k.top_of >= 0 || k.link != 0 {
                continue;   // bz_tops と同じ絞り込み
            }
            let sd = self.def(src);
            if sd.mods_out.is_empty() {
                continue;
            }
            let sref = self.refv(src);
            let ctrl = self.s.cards[src as usize].controller;
            for m in &sd.mods_out {
                if !m["affects"].is_object() {
                    continue;
                }
                self.static_depth.set(self.static_depth.get() + 2);   // Python は base=True（印刷の特性）で照合する
                let hit = self.subject_match_o(&m["affects"], cid, ctrl, &sref, "any");   // owner 省略は持ち主を問わない（Python の _subject_match）
                self.static_depth.set(self.static_depth.get() - 2);
                if hit && eval(m, ctrl, &sref) {
                    out.push(&m["mod"]);
                }
            }
        }
        out
    }
    /// 支払うコストの増減（Python の chars の pay_cost - 印刷コスト）。コストは cost_min（既定0）より小さくならない
    fn pay_delta(&self, cid: i64, base: i64) -> i64 {
        let mut pay = base;
        let mut cmin = 0;
        let mut any = false;
        for m in self.out_mods(cid) {
            if let Some(c) = m.get("cost").and_then(|v| v.as_i64()) {
                pay += c;
                any = true;
            }
            cmin = cmin.max(m.get("cost_min").and_then(|v| v.as_i64()).unwrap_or(0));
        }
        if !any && cmin == 0 {
            return 0;
        }
        pay.max(cmin) - base
    }
    fn player_rush(&self, cid: i64) -> bool {
        self.out_mods(cid).iter().any(|m| m.get("player_rush").map_or(false, |v| v == true))
    }
    /// 与えられたブレイカーのブレイク数（バトルゾーンにある間だけ働く）
    fn granted_breaks(&self, cid: i64) -> Vec<i64> {
        if self.s.cards[cid as usize].zone != "bz" {
            return vec![];
        }
        let mut v: Vec<i64> = self.granted_kw(cid).iter().filter_map(|k| match k.as_str() { "double_breaker" => Some(2), "triple_breaker" => Some(3), _ => None }).collect();
        // 継続的効果の mod.breaks（整数）: ブレイカー能力ごとのブレイク数（Python の _chars_calc と同じく候補に加える）
        for ce in &self.s.continuous {
            if let Some(b) = ce["mod"].get("breaks").and_then(|x| x.as_i64()) {
                if self.ce_applies(ce, cid) {
                    v.push(b);
                }
            }
        }
        v
    }
    pub(crate) fn bz_tops(&self, controller: Option<i64>) -> Vec<i64> {
        self.s.zones["bz"][0]
            .iter()
            .copied()
            .filter(|&c| {
                let k = &self.s.cards[c as usize];
                k.top_of < 0 && controller.map_or(true, |p| k.controller == p) && k.link == 0
            })
            .collect()
    }
    fn refv(&self, cid: i64) -> Value {
        json!([cid, self.s.cards[cid as usize].gen])
    }
    pub(crate) fn alive(&self, r: &Value) -> bool {
        match r.as_array() {
            Some(a) if a.len() == 2 => {
                let cid = a[0].as_i64().unwrap_or(-1);
                cid >= 0 && (cid as usize) < self.s.cards.len() && self.s.cards[cid as usize].gen == a[1].as_i64().unwrap_or(-2)
            }
            _ => false,
        }
    }

    // ---- 進行 ----
    /// Python では instead の子タスクはイベントタスクの instead リストと同一オブジェクト（参照共有）で、
    /// 解決中の状態変化がリスト側にも見える。Rust では値コピーなので、決定を返す前にスタック上の実物で同期する。
    fn sync_instead(&mut self) {
        let n = self.s.tasks.len();
        for j in 0..n {
            let (applying, m) = {
                let t = &self.s.tasks[j];
                if t["t"] != "event" {
                    continue;
                }
                (t["applying"].as_bool().unwrap_or(false), t["instead"].as_array().map_or(0, |a| a.len()))
            };
            if !applying || m == 0 {
                continue;
            }
            // push は先頭を最上段に積むので、instead[x] の実体は j + m - x の段（子が積んだ段を挟むので、合う段を探す）。
            // スタックに残っていない子は解決を終えて取り除かれたもので、Python では共有オブジェクトの pc が末尾まで進んだ姿で残る
            let mut used: Vec<usize> = vec![];
            for x in (0..m).rev() {
                let (ops, selfref) = {
                    let e = &self.s.tasks[j]["instead"][x];
                    (e["ops"].clone(), e["env"]["self"].clone())
                };
                let mut found = None;
                for slot in (j + 1)..self.s.tasks.len() {
                    let cand = &self.s.tasks[slot];
                    if !used.contains(&slot) && cand["t"] == "effect" && cand["ops"] == ops && cand["env"]["self"] == selfref {
                        found = Some(slot);
                        break;
                    }
                }
                match found {
                    Some(slot) => {
                        used.push(slot);
                        self.s.tasks[j]["instead"][x] = self.s.tasks[slot].clone();
                    }
                    None => {
                        let e = &mut self.s.tasks[j]["instead"][x];
                        let n = e["ops"].as_array().map_or(0, |o| o.len()) as i64;
                        if e["pc"].as_i64().unwrap_or(0) < n {
                            e["pc"] = json!(n);
                        }
                    }
                }
            }
        }
    }

    pub fn advance(&mut self) -> R<Option<Value>> {
        Ok(if self.run_to_decision()? { self.s.waiting.clone() } else { None })
    }

    /// 次の判断が出る（true。中身は s.waiting）か終局（false）まで進める。advance と同じ進行で、判断の写しを作らない
    pub fn run_to_decision(&mut self) -> R<bool> {
        while self.s.result.is_none() {
            if self.s.waiting.is_some() {
                self.sync_instead();
                return Ok(true);
            }
            if self.s.tasks.is_empty() {
                return Err(EngErr::Illegal("task stack empty".into()));
            }
            let tt = self.s.tasks.last().unwrap()["t"].as_str().unwrap_or("").to_string();
            let cp = self.s.tasks.last().unwrap().get("cp").and_then(|v| v.as_bool()).unwrap_or(false);
            if cp && self.s.pending.iter().any(|p| p["win"] == 0) {
                self.s.tasks.push(json!({"t": "resolve_pending", "win": 0, "only_st": false}));
                continue;
            }
            let d = match tt.as_str() {
                "turn" => self.h_turn()?,
                "event" => self.h_event()?,
                "play" => self.h_play()?,
                "declare" => self.h_declare()?,
                "attack" => self.h_attack()?,
                "break" => self.h_break()?,
                "enqueue_st" => {
                    let t = self.s.tasks.pop().unwrap();
                    let win = self.s.windows.last().copied().unwrap_or(0);
                    let player = t["player"].as_i64().unwrap();
                    for pr in t["cids"].as_array().unwrap() {
                        let c = pr[0].as_i64().unwrap();
                        if self.s.cards[c as usize].zone == "hand" {
                            if t.get("strigger").and_then(|v| v.as_bool()).unwrap_or(false) {
                                self.s.ev_seq += 1;   // 「相手がS・トリガーを使った時」の合成レコード（plain には該当する誘発が無いので通し番号だけ進む）
                            }
                            self.s.seq += 1;
                            let mut p = json!({"pid": self.s.seq, "kind": "strigger", "win": win, "controller": player,
                                "src": self.refv(c), "defn": self.s.cards[c as usize].defn.clone(), "ab": -1, "env": {}});
                            if !pr[1].is_null() {
                                p["face"] = pr[1].clone();
                            }
                            self.s.pending.push(p);
                        }
                    }
                    None
                }
                "seal_release" => {
                    let t = self.s.tasks.pop().unwrap();
                    let p = t["player"].as_i64().unwrap();
                    if self.bz_tops(Some(p)).iter().any(|&c| !self.s.cards[c as usize].seals.is_empty()) {
                        return uns("seal_release");
                    }
                    None
                }
                "capture" => {
                    // 置換効果が起こすイベントを、適用待ちの束（直近の適用中の event タスク）に加える
                    let t = self.s.tasks.pop().unwrap();
                    let host = self.s.tasks.iter_mut().rev().find(|x| x["t"] == "event" && x["applying"].as_bool().unwrap_or(false));
                    match host {
                        Some(h) => h["captured"].as_array_mut().unwrap().extend(t["evs"].as_array().unwrap().iter().cloned()),
                        None => return uns("capture without host"),
                    }
                    None
                }
                "open_win" => {
                    let t = self.s.tasks.pop().unwrap();
                    self.s.windows.push(t["win"].as_i64().unwrap());
                    None
                }
                "close_win" => {
                    self.s.tasks.pop();
                    let w = self.s.windows.pop().unwrap_or(0);
                    let outer = self.s.windows.last().copied().unwrap_or(0);
                    for p in self.s.pending.iter_mut() {
                        if p["win"] == json!(w) {
                            p["win"] = json!(outer);
                        }
                    }
                    None
                }
                "swap_in" => {
                    // 入れ替えの入る側（701.26。出る側が正常に離れなかったら入れ替えない）
                    let t = self.s.tasks.pop().unwrap();
                    let (o, i) = (t["out"].clone(), t["in"].clone());
                    let oc = &self.s.cards[o[0].as_i64().unwrap() as usize];
                    if oc.zone == "bz" || oc.gen != t["out_gen_next"].as_i64().unwrap() || !self.alive(&i) {
                        None
                    } else {
                        let cid = i[0].as_i64().unwrap();
                        let env = t["env"].clone();
                        let e = self.ev_task_env(vec![json!({"ev": "move", "subject": i, "to": "bz", "reason": "put", "via": "revolution_change"})], &env);
                        let fix = json!({"t": "swap_fix", "cid": cid, "out": o, "tapped": t["tapped"]});
                        self.push(vec![e, fix]);
                        None
                    }
                }
                "invade_fix" => {
                    // 侵略: 出たクリーチャーを攻撃中のクリーチャーの上に重ねる（進化と同じ重ね処理）
                    let t = self.s.tasks.pop().unwrap();
                    let cid = t["cid"].as_i64().unwrap();
                    let onto = t["onto"].clone();
                    if self.s.cards[cid as usize].zone == "bz" && self.alive(&onto) && self.s.cards[onto[0].as_i64().unwrap() as usize].zone == "bz" {
                        self.stack(cid, onto[0].as_i64().unwrap(), false);
                    }
                    None
                }
                "swap_fix" => {
                    let t = self.s.tasks.pop().unwrap();
                    let cid = t["cid"].as_i64().unwrap();
                    if self.s.cards[cid as usize].zone == "bz" {
                        self.s.cards[cid as usize].tapped = t["tapped"].as_bool().unwrap_or(false);
                        let new = self.refv(cid);
                        for t_ in self.s.tasks.iter_mut() {
                            if t_["t"] == "attack" && t_["attacker"] == t["out"] {
                                t_["attacker"] = new.clone();   // 攻撃中なら攻撃クリーチャーを入れ替える（701.26a）
                            }
                        }
                    }
                    None
                }
                "bind" => {
                    // 移動の後、移動先にあるカードの新しい参照を変数に入れる。Python は env の辞書を親子の効果で共有するので、
                    // 同じ env（値が等しいもの）を持つ効果すべてに書く
                    let t = self.s.tasks.pop().unwrap();
                    let zone = t["zone"].as_str().unwrap_or("").to_string();
                    let refs: Vec<Value> = t["cids"].as_array().unwrap().iter().filter_map(|v| v.as_i64())
                        .filter(|&c| self.s.cards[c as usize].zone == zone).map(|c| self.refv(c)).collect();
                    let name = t["name"].as_str().unwrap_or("").to_string();
                    let env0 = t["env"].clone();
                    self.write_shared_var(&env0, &name, &refs);
                    None
                }
                "hyper" => self.h_hyper()?,
                "resolve_pending" => self.h_resolve_pending()?,
                "effect" => self.h_effect()?,
                "slayer" => {
                    let t = self.s.tasks.pop().unwrap();
                    let evs: Vec<Value> = t["pairs"].as_array().unwrap().iter()
                        .map(|p| p[1].clone()).filter(|o| self.alive(o))
                        .map(|o| json!({"ev": "move", "subject": o, "to": "graveyard", "reason": "destroy"})).collect();
                    if !evs.is_empty() {
                        let e = self.ev_task(evs);
                        self.push(vec![e]);
                    }
                    None
                }
                "battle_run" => {
                    let t = self.s.tasks.pop().unwrap();
                    if self.alive(&t["att"]) && self.alive(&t["tgt"]) {
                        self.battle(&t["att"], &t["tgt"])?;
                    }
                    None
                }
                other => return uns(format!("task {}", other)),
            };
            if let Some(d) = d {
                self.s.waiting = Some(d);
                self.sync_instead();
                return Ok(true);
            }
            self.s.steps_this_turn += 1;
            if self.s.steps_this_turn > self.step_limit {
                self.s.result = Some(json!({"winner": null, "reason": "step_limit", "turn": self.s.turn}));
            }
        }
        self.sync_instead();
        Ok(false)
    }

    pub fn answer(&mut self, choice: Vec<i64>) -> R<()> {
        let d = match &self.s.waiting {
            Some(d) => d,
            None => return Err(EngErr::Illegal("no decision pending".into())),
        };
        let n = d["options"].as_array().map_or(0, |a| a.len()) as i64;
        let mn = d["min"].as_i64().unwrap_or(1);
        let mx = d["max"].as_i64().unwrap_or(1);
        let mut seen = std::collections::BTreeSet::new();
        for &i in &choice {
            seen.insert(i);
        }
        if seen.len() != choice.len() || !(mn <= choice.len() as i64 && choice.len() as i64 <= mx) || choice.iter().any(|&i| i < 0 || i >= n) {
            return Err(EngErr::Illegal(format!("bad choice {:?} for {}", choice, d["kind"])));
        }
        let keys: Vec<Value> = choice.iter().map(|&i| d["options"][i as usize]["key"].clone()).collect();
        self.log.push(json!({"p": d["player"], "kind": d["kind"], "choice": choice, "keys": keys}));
        self.s.tasks.last_mut().unwrap()["answer"] = json!(choice);
        self.last_opts = match self.s.waiting.take() {
            Some(mut d) => match d.as_object_mut().and_then(|o| o.remove("options")) { Some(Value::Arr(a)) => Some(std::sync::Arc::unwrap_or_clone(a)), _ => None },
            _ => None,
        };
        Ok(())
    }

    /// 答えが届いた直後の再入なら、出した時の選択肢をそのまま返す（局面は変わっていないので列挙し直しても同じ）
    fn answered_opts(&mut self) -> Option<Vec<Value>> {
        let o = self.last_opts.take();
        if self.s.tasks.last().map_or(false, |t| t.get("answer").is_some()) { o } else { None }
    }

    fn ask(&mut self, player: i64, kind: &str, options: Vec<Value>, mn: usize, mx: usize) -> Ask {
        let t = self.s.tasks.last_mut().unwrap();
        if let Some(a) = t.as_object_mut().unwrap().remove("answer") {
            return Ask::Answer(a.as_array().unwrap().iter().map(|v| v.as_u64().unwrap() as usize).collect());
        }
        if mn == mx && mx == options.len() && kind != "order_cards" {
            return Ask::Answer((0..options.len()).collect());
        }
        Ask::Decision(json!({"player": player, "kind": kind, "options": options, "min": mn, "max": mx, "prompt": ""}))
    }

    fn push(&mut self, tasks: Vec<Value>) {
        for t in tasks.into_iter().rev() {
            self.s.tasks.push(t);
        }
    }

    fn ev_task(&self, evs: Vec<Value>) -> Value {
        json!({"t": "event", "evs": evs, "i": 0, "rp": 0, "skip": [], "instead": [], "captured": [], "applying": false})
    }

    /// 効果の解決者が起こす移動に、起こしたプレイヤーと発生源（効果帰属）を記録する（Python 版 ev_task(evs, env)）
    fn ev_task_env(&self, evs: Vec<Value>, env: &Value) -> Value {
        let you = env["you"].as_i64();
        let evs: Vec<Value> = evs
            .into_iter()
            .map(|mut e| {
                if e["ev"] == "move" || e["ev"] == "tap" || e["ev"] == "untap" {
                    if let Some(y) = you {
                        if e.get("by").is_none() {
                            e["by"] = json!(y);
                        }
                        if let Some(sr) = env.get("self").and_then(|v| v.as_array()) {
                            let src = sr[0].as_i64().unwrap();
                            if e.get("cause_defn").is_none() {
                                let cause = self.s.cards[src as usize].defn.clone();
                                e["cause"] = json!(cause);
                                e["cause_defn"] = json!(cause);
                                let ck = if self.def(src).types.iter().any(|t| t == "spell") { "spell" } else { "ability" };
                                e["cause_kind"] = json!(ck);
                            }
                        }
                    }
                }
                e
            })
            .collect();
        if env.get("capture").and_then(|v| v.as_bool()).unwrap_or(false) {
            // 置換効果の中で起こすイベントは、元の束に加えて同時に適用する（609.9）
            let evs: Vec<Value> = evs.into_iter().map(|mut e| { e["replaced"] = json!(true); e }).collect();
            return json!({"t": "capture", "evs": evs});
        }
        if env.get("no_replace").and_then(|v| v.as_bool()).unwrap_or(false) {
            let evs: Vec<Value> = evs.into_iter().map(|mut e| { e["replaced"] = json!(true); e }).collect();
            return self.ev_task(evs);
        }
        self.ev_task(evs)
    }

    /// 数えるだけのセレクタ（Python の candidates）。選ばせない。ref 変数／ゾーン(owner you,opp・from_top 整数・filter・other)だけ。
    /// 「EXライフ」シールド: 指したクリーチャーに紐付いた、今もシールドゾーンにあるカード（Python selectors と同じ）
    fn exlife_cands(&self, name: &str, env: &Value) -> Vec<i64> {
        let refs: Vec<Value> = if name == "self" {
            vec![env["self"].clone()]
        } else {
            env["vars"].get(name).and_then(|v| v.as_array()).cloned().unwrap_or_default()
        };
        let refs: Vec<Value> = refs.into_iter().filter(|r| r.is_array() && self.alive(r)).collect();
        let mut out = vec![];
        for p in 0..2 {
            for &c in self.zl("shield", p) {
                if let Some(x) = &self.s.cards[c as usize].exlife_of {
                    if refs.iter().any(|r| r == x) {
                        out.push(c);
                    }
                }
            }
        }
        out
    }

    fn candidates_ro(&self, sel: &Value, env: &Value) -> R<Vec<i64>> {
        let obj = match sel.as_object() {
            Some(o) => o,
            None => return uns("cands sel"),
        };
        if let Some(n) = obj.get("exlife_of").and_then(|v| v.as_str()) {
            if obj.keys().all(|k| *k == "exlife_of" || *k == "count") {
                return Ok(self.exlife_cands(n, env));
            }
        }
        for k in obj.keys() {
            if !["zone", "owner", "from_top", "filter", "ref", "other", "exclude"].contains(&*k) {
                return uns(format!("cands key {}", k));
            }
        }
        let you = env["you"].as_i64().unwrap();
        let mut lst: Vec<i64>;
        if let Some(name) = sel.get("ref").and_then(|v| v.as_str()) {
            let refs: Vec<Value> = if name == "self" {
                vec![env["self"].clone()]
            } else if name == "subject" || name == "event.subject" {
                // 出来事の主体（subject は event.subject の別名。Python と同じ）
                match env.get("event").and_then(|e| e.get("subject")).filter(|v| v.is_array()) { Some(v) => vec![v.clone()], None => vec![] }
            } else if name == "self_moved" || name == "self_entered" || name == "crossed" || name.starts_with("event.") {
                return uns("cands ref");
            } else {
                env["vars"].get(name).and_then(|v| v.as_array()).cloned().unwrap_or_default()
            };
            lst = refs.iter().filter(|r| self.alive(r)).map(|r| r[0].as_i64().unwrap()).collect();
        } else {
            // owner any: ターン・プレイヤーから順に両者（114.2a）
            let players: Vec<i64> = match sel.get("owner").and_then(|v| v.as_str()).unwrap_or("you") {
                "you" => vec![you],
                "opp" => vec![1 - you],
                "any" => vec![self.s.active, 1 - self.s.active],
                _ => return uns("cands owner"),
            };
            lst = self.zone_cands(sel, &players)?;
            if sel.get("other").and_then(|v| v.as_bool()).unwrap_or(false) {
                if let Some(me) = env.get("self").and_then(|v| v.as_array()) {
                    let m = me[0].as_i64().unwrap();
                    lst.retain(|&c| c != m);
                }
            }
        }
        if let Some(f) = sel.get("filter") {
            let f = &self.bake_filter(f, env)?;
            let mut keep = vec![];
            for &c in &lst {
                if self.filter_ok(c, f)? {
                    keep.push(c);
                }
            }
            lst = keep;
        }
        self.apply_exclude(sel, lst, env)
    }

    /// ゾーン経路の候補（Python の candidates と同じ）: zone は名前か名前の配列。プレイヤーごとにゾーンを順に並べる。
    /// from_top は単一ゾーンならそのプレイヤーの並び全体に、複数ゾーンなら山札だけに効く（「手札または山札の上1枚」）
    fn zone_cands(&self, sel: &Value, players: &[i64]) -> R<Vec<i64>> {
        let zs: Vec<String> = match &sel["zone"] {
            Value::Str(z) => vec![z.as_str().to_string()],
            Value::Arr(a) => a.iter().filter_map(|x| x.as_str().map(String::from)).collect(),
            _ => return uns("cands zone"),
        };
        for z in &zs {
            if !["hand", "deck", "graveyard", "mana", "bz", "shield"].contains(&z.as_str()) {
                return uns(format!("cands zone {}", z));
            }
        }
        let ft = match sel.get("from_top") {
            None => None,
            Some(n) => match n.as_i64() { Some(n) => Some(n.max(0) as usize), None => return uns("from_top expr") },
        };
        let mut out = vec![];
        for &p in players {
            let mut lst: Vec<i64> = vec![];
            for z in &zs {
                let mut part = if z == "bz" { self.bz_tops(Some(p)) } else { self.zl(z, p).clone() };
                if let Some(n) = ft {
                    if zs.len() > 1 && z == "deck" {
                        part.truncate(n);
                    }
                }
                lst.extend(part);
            }
            if let Some(n) = ft {
                if zs.len() == 1 {
                    lst.truncate(n);
                }
            }
            out.extend(lst);
        }
        Ok(out)
    }

    /// 特性の JSON（lki の chars）でのフィルタ照合。種類・文明・種族の鍵だけ（Python の filter_match に lki を渡した時と同じ）
    fn filter_ok_chars(ch: &Value, f: &Value) -> bool {
        let strs = |v: &Value| -> Vec<String> {
            match v {
                Value::Str(x) => vec![x.as_str().to_string()],
                Value::Arr(a) => a.iter().filter_map(|x| x.as_str().map(String::from)).collect(),
                _ => vec![],
            }
        };
        let types = strs(&ch["types"]);
        let civs = strs(&ch["civs"]);
        let races = strs(&ch["races"]);
        for (k, v) in f.as_object().into_iter().flatten() {
            let ok = match *k {
                "types" => strs(v).iter().any(|x| types.contains(x)),
                "not_types" => !strs(v).iter().any(|x| types.contains(x)),
                "civs" => strs(v).iter().any(|x| civs.contains(x)),
                "races" => strs(v).iter().any(|x| races.contains(x)),
                "race_has" => v.as_str().map_or(false, |p| races.iter().any(|r| r.contains(p))),
                "multicolor" => (civs.len() > 1) == v.as_bool().unwrap_or(false),
                _ => false,
            };
            if !ok {
                return false;
            }
        }
        true
    }

    /// 「〜以外の」参照除外（Python の select の exclude）: ゾーン経路の候補（filter 適用後）から、exclude が指すカードをすべて引く。
    /// ref／under_of の経路には適用しない（Python と同じ）
    fn apply_exclude(&self, sel: &Value, lst: Vec<i64>, env: &Value) -> R<Vec<i64>> {
        let ex = match sel.get("exclude") { Some(e) => e, None => return Ok(lst) };
        if sel.get("ref").is_some() || sel.get("under_of").is_some() {
            return Ok(lst);
        }
        let subs: Vec<Value> = match ex.as_array() { Some(a) => a.clone(), None => vec![ex.clone()] };
        let mut out_ids: Vec<i64> = vec![];
        for sub in &subs {
            if sub.get("ref").map_or(false, |v| v == "self") && sub.as_object().map_or(false, |o| o.len() == 1) {
                let me = &env["self"];
                if self.alive(me) { out_ids.push(me[0].as_i64().unwrap()); }
            } else {
                out_ids.extend(self.candidates_ro(sub, env)?);
            }
        }
        Ok(lst.into_iter().filter(|c| !out_ids.contains(c)).collect())
    }

    /// フィルタの値が式（{cost_of: ...} など）なら解決時に数へ置き換える（Python の select と同じ前評価）
    fn bake_filter(&self, f: &Value, env: &Value) -> R<Value> {
        let o = match f.as_object() { Some(o) => o, None => return Ok(f.clone()) };
        if !o.values().any(|v| v.is_object()) {
            return Ok(f.clone());
        }
        let mut out = crate::val::Map::new();
        for (k, v) in o {
            out.insert(k.clone(), if v.is_object() { json!(self.eval_num(v, env)?) } else { v.clone() });
        }
        Ok(Value::Object(out))
    }

    fn eval_num(&self, x: &Value, env: &Value) -> R<i64> {
        if let Some(n) = x.as_i64() {
            return Ok(n);
        }
        if let Some(v) = x.get("cost_of") {
            // 参照カード（複数なら最大）のコスト。参照は変数名か {ref: 名前}、"self" は自分
            let name = v.get("ref").and_then(|r| r.as_str()).or(v.as_str()).unwrap_or("");
            let refs: Vec<Value> = if name == "self" { vec![env["self"].clone()] }
                else if name.starts_with("event.") || name == "crossed" { return uns("cost_of ref"); }
                else { env["vars"].get(name).and_then(|a| a.as_array()).cloned().unwrap_or_default() };
            return Ok(refs.iter().filter_map(|r| r[0].as_i64()).map(|c| self.def(c).cost).max().unwrap_or(0));
        }
        if let Some(tc) = x.get("turn_count") {
            // このターンに〜した回数（履歴カウンタ hist:<kind>:<player> の合計。Python の _turn_count の一般形）
            let kind = tc.get("kind").and_then(|v| v.as_str()).unwrap_or("");
            if !["broken", "shield_put", "shield_left", "battle_win"].contains(&kind) {
                return uns("turn_count kind");
            }
            let you = env["you"].as_i64().unwrap();
            let ps: Vec<i64> = match tc.get("owner").and_then(|v| v.as_str()).unwrap_or("you") {
                "you" => vec![you], "opp" => vec![1 - you], "any" => vec![0, 1], _ => return uns("turn_count owner"),
            };
            return Ok(ps.iter().map(|p| self.s.turn_counters.get(&format!("hist:{}:{}", kind, p)).and_then(|v| v.as_i64()).unwrap_or(0)).sum());
        }
        if x.is_object() && x.as_object().unwrap().len() == 1 {
            // 和・積・最小・最大（Python eval_expr の sum / mul / min / max と同じ）
            for k in ["sum", "mul", "min", "max"] {
                if let Some(a) = x.get(k).and_then(|v| v.as_array()) {
                    let vs: Vec<i64> = a.iter().map(|v| self.eval_num(v, env)).collect::<R<Vec<i64>>>()?;
                    return match k {
                        "sum" => Ok(vs.iter().sum()),
                        "mul" => Ok(vs.iter().product()),
                        "min" => vs.iter().min().copied().ok_or(EngErr::Unsupported("min empty".into())),
                        _ => vs.iter().max().copied().ok_or(EngErr::Unsupported("max empty".into())),
                    };
                }
            }
            if let Some(sel) = x.get("count") {
                return Ok(self.candidates_ro(sel, env)?.len() as i64);
            }
        }
        uns("expr")
    }

    fn eval_cond(&self, c: &Value, env: &Value) -> R<bool> {
        let o = match c.as_object() {
            Some(o) if o.len() == 1 => o,
            _ => return uns("cond shape"),
        };
        let (k, v) = o.iter().next().unwrap();
        match *k {
            "exists" => Ok(!self.candidates_ro(v, env)?.is_empty()),
            "cmp" => {
                let a = v.as_array().filter(|a| a.len() == 3);
                let a = match a {
                    Some(a) => a,
                    None => return uns("cmp shape"),
                };
                let (x, y) = (self.eval_num(&a[0], env)?, self.eval_num(&a[2], env)?);
                Ok(match a[1].as_str().unwrap_or("") {
                    "<" => x < y,
                    "<=" => x <= y,
                    "==" => x == y,
                    ">=" => x >= y,
                    ">" => x > y,
                    _ => return uns("cmp op"),
                })
            }
            "not" => Ok(!self.eval_cond(v, env)?),
            "marked" => {
                // mark した印（scope: game はゲーム中ずっと〔名前＋プレイヤー番号〕、turn はそのターンだけ）
                let name = v.get("name").and_then(|x| x.as_str()).unwrap_or("");
                if v.get("scope").and_then(|x| x.as_str()) == Some("game") {
                    Ok(self.s.game_counters.get(&format!("{}:{}", name, env["you"].as_i64().unwrap_or(0))).map_or(false, |x| x.as_i64().unwrap_or(0) != 0))
                } else {
                    Ok(self.s.turn_counters.get(name).map_or(false, |x| x.as_i64().unwrap_or(0) != 0))
                }
            }
            "all" | "any" => {
                let l = match v.as_array() {
                    Some(l) => l,
                    None => return uns("cond list"),
                };
                let mut rs = vec![];
                for x in l {
                    rs.push(self.eval_cond(x, env)?);
                }
                Ok(if *k == "all" { rs.iter().all(|&b| b) } else { rs.iter().any(|&b| b) })
            }
            "is_turn" => {
                let you = env["you"].as_i64().unwrap();
                let p = match v.as_str() {
                    Some("you") => you,
                    Some("opp") => 1 - you,
                    _ => return uns("is_turn"),
                };
                Ok(self.s.active == p)
            }
            "extra_turn" => Ok(self.s.extra_turn == v.as_bool().unwrap_or(false)),   // 第263弾
            "flipped" => {   // このカード自身が裏返しか（両面フィールドの裏側）
                let me = env["self"].as_array().and_then(|a| a[0].as_i64());
                Ok(match me { Some(c) if self.alive(&env["self"]) => self.s.cards[c as usize].flipped == v.as_bool().unwrap_or(false), _ => false })
            }
            "hyper" => {   // このカード自身がハイパーモードか
                let me = env["self"].as_array().and_then(|a| a[0].as_i64());
                Ok(match me { Some(c) if self.alive(&env["self"]) => self.s.cards[c as usize].hyper == v.as_bool().unwrap_or(false), _ => false })
            }
            "tapped" => {   // 第687弾: このカード自身がタップしているか
                let me = env["self"].clone();
                if !self.alive(&me) {
                    return Ok(false);
                }
                Ok(self.s.cards[me[0].as_i64().unwrap() as usize].tapped == v.as_bool().unwrap_or(false))
            }
            _ => uns(format!("cond {}", k)),
        }
    }

    /// セレクタの解決（Python 版 select の、ゾーン指定・枚数・選ぶ人・types 絞り込みだけの版）。
    /// Ok(Ok(cids)) か Ok(Err(decision))。
    fn select(&mut self, sel: &Value, env: &Value) -> R<Result<Vec<i64>, Value>> {
        if let Some(c) = self.s.tasks.last().unwrap()["os"].get("chosen") {
            return Ok(Ok(c.as_array().unwrap().iter().map(|v| v.as_i64().unwrap()).collect()));
        }
        let obj = sel.as_object().unwrap();
        let you = env["you"].as_i64().unwrap();
        if let Some(n) = obj.get("exlife_of").and_then(|v| v.as_str()) {
            if obj.keys().all(|k| *k == "exlife_of" || *k == "count") && sel.get("count").map_or(true, |c| c == 1) {
                let l = self.exlife_cands(n, env);
                if l.len() > 1 {
                    return uns("exlife_of choose");
                }
                return Ok(Ok(l));
            }
        }
        if sel.get("ref").map_or(false, |v| v == "self") && obj.keys().all(|k| *k == "ref" || *k == "count") && sel.get("count").map_or(true, |c| c == 1) {
            let me = env["self"].clone();
            return Ok(Ok(if self.alive(&me) { vec![me[0].as_i64().unwrap()] } else { vec![] }));
        }
        for k in obj.keys() {
            if !["zone", "owner", "count", "from_top", "filter", "chooser", "look", "ref", "up_to", "other", "under_of", "exclude"].contains(&*k) {
                return uns(format!("selector key {}", k));
            }
        }
        let look = sel.get("look").and_then(|v| v.as_bool()).unwrap_or(false);
        let filter: Option<Value> = match sel.get("filter") {
            Some(f) => Some(self.bake_filter(f, env)?),
            None => None,
        };
        let up_to = sel.get("up_to").and_then(|v| v.as_bool()).unwrap_or(false);
        let mut lst: Vec<i64>;
        if let Some(u) = sel.get("under_of") {
            // 「このクリーチャーの下にあるカード」（メテオバーン）
            if u != "self" {
                return uns("under_of");
            }
            let me = env["self"].clone();
            lst = if self.alive(&me) { self.s.cards[me[0].as_i64().unwrap() as usize].under.clone() } else { vec![] };
        } else if let Some(name) = sel.get("ref").and_then(|v| v.as_str()) {
            if name == "self" || name == "crossed" || (name.starts_with("event.") && name != "event.subject") {
                return uns("selector ref");
            }
            let refs: Vec<Value> = if name == "subject" || name == "event.subject" {
                // 起きた出来事の主体（event.subject の別名）
                match env.get("event").and_then(|e| e.get("subject")).filter(|v| v.is_array()) { Some(v) => vec![v.clone()], None => vec![] }
            } else if name == "self_moved" {
                // このカード自身が離れた後の姿（ちょうど1回ゾーンを移った時だけ。ラスト・バースト等。Python と同じ）
                let me = &env["self"];
                let c = &self.s.cards[me[0].as_i64().unwrap() as usize];
                if c.gen == me[1].as_i64().unwrap() + 1 && c.zone != "bz" { vec![json!([c.cid, c.gen])] } else { vec![] }
            } else if name == "self_entered" {
                // 実行されてバトルゾーンに出たこのカード自身（遅延誘発の終了時処理）。出た後の姿は世代が1つ進む
                let me = &env["self"];
                let c = &self.s.cards[me[0].as_i64().unwrap() as usize];
                if c.gen == me[1].as_i64().unwrap() + 1 && c.zone == "bz" { vec![json!([c.cid, c.gen])] } else { vec![] }
            } else {
                env["vars"].get(name).and_then(|v| v.as_array()).cloned().unwrap_or_default()
            };
            lst = refs.iter().filter(|r| self.alive(r)).map(|r| r[0].as_i64().unwrap()).collect();
        } else {
            // owner any: ターン・プレイヤーから順に両者（114.2a）
            let players: Vec<i64> = match sel.get("owner").and_then(|v| v.as_str()).unwrap_or("you") {
                "you" => vec![you],
                "opp" => vec![1 - you],
                "any" => vec![self.s.active, 1 - self.s.active],
                _ => return uns("selector owner"),
            };
            lst = self.zone_cands(sel, &players)?;
            if sel.get("other").and_then(|v| v.as_bool()).unwrap_or(false) {
                if let Some(me) = env.get("self").and_then(|v| v.as_array()) {
                    let m = me[0].as_i64().unwrap();
                    lst.retain(|&c| c != m);
                }
            }
        }
        if let Some(f) = &filter {
            let mut keep = vec![];
            for &c in &lst {
                if self.filter_ok(c, f)? {
                    keep.push(c);
                }
            }
            lst = keep;
        }
        lst = self.apply_exclude(sel, lst, env)?;
        let cnt = sel.get("count");
        // count: any = 「好きな枚数」（0枚から候補の全部まで）。count: all + up_to と同じ
        let any_n = cnt == Some(&json!("any")) || (cnt == Some(&json!("all")) && up_to);
        let up_to = up_to || any_n;
        if ((sel.get("from_top").is_some() || sel.get("ref").is_some() || sel.get("under_of").is_some()) && cnt.is_none()) || (cnt == Some(&json!("all")) && !any_n) {
            return Ok(Ok(lst));
        }
        let n = match cnt {
            _ if any_n => lst.len(),
            None => 1usize,
            Some(v) => match v.as_i64() {
                Some(n) => n.max(0) as usize,
                None => return uns("count expr"),
            },
        };
        if n.min(lst.len()) == 0 {
            return Ok(Ok(vec![]));
        }
        let random = sel.get("chooser").map_or(false, |v| v == "random");   // 「見ないで選ぶ」: 効果の使用者が無作為に選ぶ
        let chooser = match sel.get("chooser").and_then(|v| v.as_str()).unwrap_or("you") {
            "you" | "random" => you,
            "opp" => 1 - you,
            _ => return uns("chooser"),
        };
        let cands: Vec<i64> = lst
            .into_iter()
            .filter(|&c| {
                let k = &self.s.cards[c as usize];
                k.zone != "bz" || k.controller == chooser || self.permits(c, "be_chosen")
            })
            .collect();
        let n = n.min(cands.len());
        if n == 0 {
            return Ok(Ok(vec![]));
        }
        if random {
            let mut pool = cands.clone();
            let mut picked = vec![];
            for _ in 0..n.min(pool.len()) {
                let j = self.s.rng_below(pool.len() as u64) as usize;
                picked.push(pool.remove(j));
            }
            self.s.tasks.last_mut().unwrap()["os"]["chosen"] = json!(picked);
            return Ok(Ok(picked));
        }
        let opts: Vec<Value> = cands.iter().map(|&c| if look { self.card_option_look(c) } else { self.card_option(c, None) }).collect();
        let mn = if up_to { 0 } else { n };
        let mut a = match self.ask(chooser, "choose_cards", opts.clone(), mn, n) {
            Ask::Decision(d) => return Ok(Err(d)),
            Ask::Answer(a) => a,
        };
        if a.iter().any(|&i| i >= cands.len()) {
            // 公平探索で隠れた中身が決定の時と答えの時で違うと候補の数が変わる。Python と同じく範囲外の答えは捨て、足りなければ聞き直す
            a.retain(|&i| i < cands.len());
            if a.len() < mn {
                a = match self.ask(chooser, "choose_cards", opts, mn, n) {
                    Ask::Decision(d) => return Ok(Err(d)),
                    Ask::Answer(a) => a,
                };
            }
        }
        let chosen: Vec<i64> = a.iter().map(|&i| cands[i]).collect();
        self.s.tasks.last_mut().unwrap()["os"]["chosen"] = json!(chosen);
        for &c in &chosen {
            let k = &self.s.cards[c as usize];
            if k.zone == "bz" && k.controller != chooser {
                self.s.ev_seq += 1;   // 「相手がこのクリーチャーを選んだ時」の収集（plain には該当する誘発が無いので通し番号だけ進む）
            }
        }
        Ok(Ok(chosen))
    }

    /// フィルタの照合（Python 版 filter_match の、plain の札で値が定義どおりになるキーだけ。他は Unsupported）
    /// フィルタが見るパワー: 特性（継続的効果・条件つき修整込み）。常在型の条件の入れ子（2段目以降）では印刷のパワー
    fn filter_power(&self, cid: i64) -> i64 {
        if self.static_depth.get() > 1 || self.chars_busy.get() == cid { self.def(cid).power } else { self.power(cid) }
    }

    /// 名前の集合（主名＋G・リンクの追加名。Python filter_match の names と同じ。plain では名前を足す効果は無い）
    fn names_of(&self, cid: i64) -> Vec<String> {
        let n = self.def(cid).name.clone();
        let x = &self.s.cards[cid as usize].extra_name;
        if !x.is_empty() && *x != n { vec![n, x.clone()] } else { vec![n] }
    }

    fn filter_ok(&self, cid: i64, f: &Value) -> R<bool> {
        let d = self.def(cid);
        let c = &self.s.cards[cid as usize];
        let sl = |v: &Value| -> Vec<String> {
            match v {
                Value::Str(x) => vec![x.as_str().to_string()],
                Value::Arr(a) => a.iter().filter_map(|x| x.as_str().map(|y| y.to_string())).collect(),
                _ => vec![],
            }
        };
        for (k, v) in f.as_object().unwrap() {
            let ok = match *k {
                "types" => { let et = self.eff_types(cid); sl(v).iter().any(|t| et.contains(t)) },
                "not_types" => { let et = self.eff_types(cid); !sl(v).iter().any(|t| et.contains(t)) },
                "civs" => sl(v).iter().any(|t| d.civs.contains(t)),
                "not_civs" => !sl(v).iter().any(|t| d.civs.contains(t)),
                "races" => sl(v).iter().any(|t| d.races.contains(t)),
                "race_has" => d.races.iter().any(|r| r.contains(v.as_str().unwrap_or("\u{0}"))),
                // 名前（Python filter_match と同じ。名前の集合は主名＋G・リンクの追加名。文字列形とリスト形）
                "name" => { let ns = self.names_of(cid); sl(v).iter().any(|w| ns.contains(w)) },
                "not_name" => { let ns = self.names_of(cid); !v.as_str().map_or(false, |w| ns.iter().any(|n| n == w)) },
                "name_has" => { let ns = self.names_of(cid); sl(v).iter().all(|p| ns.iter().any(|n| n.contains(p.as_str()))) },
                "name_not_has" => { let ns = self.names_of(cid); !sl(v).iter().any(|p| ns.iter().any(|n| n.contains(p.as_str()))) },
                "keyword" => d.keywords.iter().any(|x| Some(x.as_str()) == v.as_str())
                    || (self.static_depth.get() <= 1 && self.chars_busy.get() != cid && self.granted_kw(cid).iter().any(|x| Some(x.as_str()) == v.as_str())),   // 与えられたキーワードも特性として数える
                "cost_le" => d.cost <= v.as_i64().ok_or(EngErr::Unsupported("filter expr".into()))?,
                "cost_ge" => d.cost >= v.as_i64().ok_or(EngErr::Unsupported("filter expr".into()))?,
                "cost_odd" => (d.cost % 2 == 1) == v.as_bool().unwrap_or(false),   // 第692弾: コストが奇数か
                "power_mod" => {   // 第767弾: パワーの剰余（現在のパワーで判定）
                    let m = v.get("mod").and_then(|x| x.as_i64()).unwrap_or(0);
                    let eq = v.get("eq").and_then(|x| x.as_i64()).unwrap_or(-1);
                    m >= 2 && self.filter_power(cid) % m == eq
                }
                "power_le" => self.filter_power(cid) <= v.as_i64().ok_or(EngErr::Unsupported("filter expr".into()))?,
                "power_ge" => self.filter_power(cid) >= v.as_i64().ok_or(EngErr::Unsupported("filter expr".into()))?,
                "tapped" => c.tapped == v.as_bool().unwrap_or(false),
                "multicolor" => (d.civs.len() > 1) == v.as_bool().unwrap_or(false),
                "evolution" => self.def(cid).types.iter().any(|t| t == "evolution") == v.as_bool().unwrap_or(false),
                "colorless" => (d.civs.is_empty() || (d.civs.len() == 1 && d.civs[0] == "zero")) == v.as_bool().unwrap_or(false),
                "hyper" => c.hyper == v.as_bool().unwrap_or(false),
                "entered_from" => c.entered_from.as_str() == v.as_str().unwrap_or("\u{0}"),
                "entered_this_turn" => (c.entered_turn == self.s.turn) == v.as_bool().unwrap_or(false),
                "exlife" => c.exlife_of.is_some() == v.as_bool().unwrap_or(false),
                "sforce" => d.abil.iter().any(|ab| ab.get("sforce").and_then(|x| x.as_bool()).unwrap_or(false)
                    || ab.get("effect").and_then(|e| e.as_array()).map(|eff| eff.iter().any(|o| o.get("op").and_then(|x| x.as_str()) == Some("sforce_link"))).unwrap_or(false)) == v.as_bool().unwrap_or(false),
                // pattern（第528弾）: keyword_patterns の展開形を定義に持つか（Python 版 _pattern_of と同判定）
                "pattern" => match v.as_str() {
                    Some("joe") => d.abil.iter().any(|ab| ab.get("mod").and_then(|m| m.get("opt_reduce")).and_then(|o| o.get("then")).and_then(|t| t.as_str()) == Some("deck_bottom_draw")),
                    Some("bad") => d.abil.iter().any(|ab| ab.get("mod").and_then(|m| m.get("opt_reduce")).and_then(|o| o.get("then")).and_then(|t| t.as_str()) == Some("destroy")),
                    // knight_magic（第740弾）: 呪文本体（ツインパクトは呪文面）に if＋may 再実行イディオムがあるか（Python 版 _pattern_of と同判定）
                    Some("knight_magic") => {
                        let has_km = |ops: &Vec<crate::val::Value>| ops.iter().any(|o| {
                            o.get("op").and_then(|x| x.as_str()) == Some("if")
                                && o.get("cond").and_then(|c| c.get("exists")).map(|ex| {
                                    ex.get("zone").and_then(|x| x.as_str()) == Some("bz")
                                        && ex.get("owner").and_then(|x| x.as_str()) == Some("you")
                                        && ex.get("filter").and_then(|f| f.get("race_has")).and_then(|x| x.as_str()) == Some("ナイト")
                                }).unwrap_or(false)
                                && o.get("then").and_then(|t| t.as_array()).map(|th| th.iter().any(|t| {
                                    t.get("op").and_then(|x| x.as_str()) == Some("may")
                                })).unwrap_or(false)
                        });
                        has_km(&d.spell) || d.faces.iter().any(|f| has_km(&f.spell))
                    },
                    Some("mach_fighter") => d.abil.iter().any(|ab| {
                        ab.get("kind").and_then(|x| x.as_str()) == Some("trigger")
                            && ab.get("when").map(|w| w.get("event").and_then(|x| x.as_str()) == Some("move")
                                && w.get("to").and_then(|x| x.as_str()) == Some("bz")
                                && w.get("subject").and_then(|x| x.as_str()) == Some("self")).unwrap_or(false)
                            && ab.get("effect").and_then(|e| e.as_array()).map(|eff| eff.iter().any(|o| {
                                o.get("op").and_then(|x| x.as_str()) == Some("modify")
                                    && o.get("select").and_then(|s| s.get("ref")).and_then(|x| x.as_str()) == Some("self")
                                    && o.get("mod").and_then(|m| m.get("allow")).and_then(|a| a.as_array()).map(|al| al.iter().any(|x| {
                                        x.get("action").and_then(|y| y.as_str()) == Some("attack_creature")
                                            && x.get("other").and_then(|ot| ot.get("tapped")).and_then(|t| t.as_bool()) == Some(false)
                                    })).unwrap_or(false)
                            })).unwrap_or(false)
                    }),
                    _ => return uns::<bool>("pattern value".to_string()),
                },
                "any_of" => {
                    let mut hit = false;
                    for sub in v.as_array().unwrap() {
                        if self.filter_ok(cid, sub)? {
                            hit = true;
                            break;
                        }
                    }
                    hit
                }
                other => return uns(format!("filter key {}", other)),
            };
            if !ok {
                return Ok(false);
            }
        }
        Ok(true)
    }

    fn build_steps(&self, _p: i64) -> R<Vec<Value>> {
        if !self.s.step_mods.is_empty() {
            return uns("step_mods");
        }
        Ok(self.rules.steps.iter().map(|x| json!(x)).collect())
    }

    // ---- ターン ----
    fn h_turn(&mut self) -> R<Option<Value>> {
        if self.s.skip_rest {
            // 残りのステップを行わずに次のターンへ（ターン終了時の誘発もなし）。状況起因処理と待機はこのターンのうちに
            self.s.skip_rest = false;
            let n = self.s.tasks.last().unwrap()["steps"].as_array().unwrap().len();
            self.tset("i", json!(n));
            self.expire("end_of_turn")?;
            return Ok(None);
        }
        let (i, n) = {
            let t = self.s.tasks.last().unwrap();
            (t["i"].as_i64().unwrap(), t["steps"].as_array().unwrap().len() as i64)
        };
        if i < n {
            let name = self.s.tasks.last().unwrap()["steps"][i as usize].as_str().unwrap().to_string();
            self.s.step = name.clone();
            return match name.as_str() {
                "start" => self.st_start(),
                "draw" => self.st_draw(),
                "charge" => self.st_charge(),
                "main" => self.st_main(),
                "attack" => self.st_attack(),
                "end" => self.st_end(),
                other => uns(format!("step {}", other)),
            };
        }
        // 512 次のターンへ
        for c in self.s.hold.clone() {   // 512.1 保留状態のカードは墓地へ（誘発なし。Python の turn と同じ）
            self.raw_move(c, "graveyard", "top", None);
        }
        let mut was_extra = !self.s.extra_turns.is_empty();
        self.s.active = if was_extra { self.s.extra_turns.remove(0) } else { 1 - self.s.active };
        // 第917弾: 次のターンをとばす（op skip_turn が積んだ分をここで消費する）
        while self.s.skip_turns.contains(&self.s.active) {
            if let Some(pos) = self.s.skip_turns.iter().position(|&x| x == self.s.active) {
                self.s.skip_turns.remove(pos);
            }
            was_extra = !self.s.extra_turns.is_empty();
            self.s.active = if was_extra { self.s.extra_turns.remove(0) } else { 1 - self.s.active };
        }
        self.s.extra_turn = was_extra;   // 第263弾: このターンが追加ターンか（cond {extra_turn} の読み先）
        self.s.turn += 1;
        if self.s.turn > self.turn_limit {
            self.s.result = Some(json!({"winner": null, "reason": "turn_limit", "turn": self.s.turn}));
        }
        let steps = self.build_steps(self.s.active)?;
        let t = self.s.tasks.last_mut().unwrap();
        t["steps"] = json!(steps);
        t["i"] = json!(0);
        t["sub"] = json!(0);
        Ok(None)
    }

    fn step_done(&mut self) {
        let t = self.s.tasks.last_mut().unwrap();
        t["i"] = json!(t["i"].as_i64().unwrap() + 1);
        t["sub"] = json!(0);
    }

    fn st_start(&mut self) -> R<Option<Value>> {
        let a = self.s.active;
        for c in self.zl("bz", a).clone() {
            if self.s.cards[c as usize].controller == a {
                self.s.cards[c as usize].hyper = false;
            }
        }
        self.s.steps_this_turn = 0;
        self.s.prev_counters = self.s.turn_counters.clone();
        self.s.turn_counters = Map::new();
        // 継続的効果・遅延効果の期限切れ（「次の自分のターンのはじめまで」）
        {
            let key = format!("until_turn_start:{}", a);
            self.s.delayed.retain(|d| d["duration"] != json!(key));
        }
        let n_cont = self.s.continuous.len();
        {
            let key = format!("until_turn_start:{}", a);
            self.s.continuous.retain(|c| c["duration"] != json!(key));
        }
        // サイレントスキルは能力を持つカードだけ。plain では候補なし
        let mut zs = self.bz_tops(Some(a));
        zs.extend(self.zl("mana", a).iter().copied());
        let frozen: Vec<i64> = zs.iter().copied().filter(|&c| self.s.cards[c as usize].no_untap_next).collect();
        for &c in &frozen {
            self.s.cards[c as usize].no_untap_next = false;
        }
        let untap: Vec<Value> = zs
            .iter()
            .copied()
            .filter(|&c| self.s.cards[c as usize].tapped && self.permits(c, "untap_at_start") && !frozen.contains(&c))
            .map(|c| json!({"ev": "untap", "subject": self.refv(c)}))
            .collect();
        self.step_done();
        let mut ts = vec![];
        if !untap.is_empty() {
            ts.push(self.ev_task(untap));
        }
        ts.push(self.ev_task(vec![json!({"ev": "turn_start", "player": a})]));
        self.push(ts);
        if self.s.continuous.len() != n_cont {
            self.sba()?;   // 期限切れでパワー0以下になったものを先に破壊（703.1）
        }
        Ok(None)
    }

    fn st_draw(&mut self) -> R<Option<Value>> {
        self.step_done();
        if !(self.s.turn == 1 && self.s.active == self.s.first_player) {
            let t = self.ev_task(vec![json!({"ev": "draw", "player": self.s.active, "turn_draw": true})]);
            self.push(vec![t]);
        }
        Ok(None)
    }

    fn distinct_hand_options(&self, p: i64, verb: &str) -> Vec<Value> {
        let mut seen = std::collections::BTreeSet::new();
        let mut out = vec![];
        for &cid in self.zl("hand", p) {
            let dfn = self.s.cards[cid as usize].defn.clone();
            if seen.insert(dfn.clone()) {
                out.push(json!({"key": format!("{}:{}", verb, dfn), "cid": cid, "name": self.rules.cards[&dfn].name}));
            }
        }
        out
    }

    fn st_charge(&mut self) -> R<Option<Value>> {
        let a = self.s.active;
        let mut opts = self.distinct_hand_options(a, "charge");
        opts.push(json!({"key": "pass"}));
        let ans = match self.ask(a, "charge", opts.clone(), 1, 1) {
            Ask::Decision(d) => return Ok(Some(d)),
            Ask::Answer(a) => a,
        };
        self.step_done();
        let o = &opts[ans[0]];
        if o["key"] != "pass" {
            let cid = o["cid"].as_i64().unwrap();
            let t = self.ev_task(vec![json!({"ev": "move", "subject": self.refv(cid), "to": "mana", "reason": "charge"})]);
            self.push(vec![t]);
        }
        Ok(None)
    }

    fn st_main(&mut self) -> R<Option<Value>> {
        let a = self.s.active;
        let opts = match self.answered_opts() {
            Some(o) => o,
            None => {
                let mut opts = self.play_options(a);
                opts.extend(self.hyper_options(a));   // ハイパー化（十字ギア・ビビッドローの選択肢は plain では出ない）
                opts.push(json!({"key": "pass"}));
                opts
            }
        };
        let ans = match self.ask(a, "main", opts.clone(), 1, 1) {
            Ask::Decision(d) => return Ok(Some(d)),
            Ask::Answer(x) => x,
        };
        if opts[ans[0]]["key"] == "pass" {
            self.step_done();
            return Ok(None);
        }
        let o = &opts[ans[0]];
        let cid = o["cid"].as_i64().unwrap();
        if o.get("hyper_act").and_then(|v| v.as_bool()).unwrap_or(false) {
            self.push(vec![json!({"t": "hyper", "cid": cid, "player": a})]);
            return Ok(None);
        }
        let gen = self.s.cards[cid as usize].gen;
        let a = self.s.active;
        let mut t = json!({"t": "play", "cid": cid, "player": a, "free": false, "phase": "start", "gen": gen});
        if let Some(f) = o.get("face") {
            t["face"] = f.clone();
        }
        if o.get("rush").and_then(|v| v.as_bool()).unwrap_or(false) {
            t["rush"] = json!(true);
            if o.get("abyss").and_then(|v| v.as_bool()).unwrap_or(false) {
                t["abyss"] = json!(true);
            }
        }
        self.push(vec![t]);
        Ok(None)
    }

    /// ハイパー化の選択肢（Python の _hyper_options）: ハイパーモードでなく、タップできる他の自分のクリーチャーがいるもの
    fn hyper_options(&self, p: i64) -> Vec<Value> {
        let mut out = vec![];
        let tops = self.bz_tops(Some(p));
        let allies = tops.iter().filter(|&&c| !self.s.cards[c as usize].tapped).count() as i64;
        for &c in &tops {
            let d = self.def(c);
            if self.s.cards[c as usize].hyper || !(d.hyper || d.over_hyper) {
                continue;
            }
            let need = if d.over_hyper { 2 } else { 1 };
            let others = allies - if self.s.cards[c as usize].tapped { 0 } else { 1 };
            if others >= need {
                out.push(json!({"key": format!("hyper:{}", self.s.cards[c as usize].defn), "cid": c, "hyper_act": true}));
            }
        }
        out
    }

    /// ハイパーモードの解放（Python の h_hyper）: 他の自分のクリーチャーをタップし、このクリーチャーをハイパーモードにする
    fn h_hyper(&mut self) -> R<Option<Value>> {
        let (cid, p) = {
            let t = self.s.tasks.last().unwrap();
            (t["cid"].as_i64().unwrap(), t["player"].as_i64().unwrap())
        };
        if self.s.cards[cid as usize].zone != "bz" || self.s.cards[cid as usize].hyper {
            self.s.tasks.pop();
            return Ok(None);
        }
        let need = if self.def(cid).over_hyper { 2 } else { 1 };
        let cands: Vec<i64> = self.bz_tops(Some(p)).into_iter().filter(|&x| x != cid && !self.s.cards[x as usize].tapped).collect();
        if (cands.len() as i64) < need {
            self.s.tasks.pop();
            return Ok(None);
        }
        let opts: Vec<Value> = cands.iter().map(|&x| self.card_option(x, None)).collect();
        let ans = match self.ask(p, "choose_cards", opts, need as usize, need as usize) {
            Ask::Decision(d) => return Ok(Some(d)),
            Ask::Answer(x) => x,
        };
        let targets: Vec<i64> = ans.iter().map(|&i| cands[i]).collect();
        self.s.cards[cid as usize].hyper = true;
        self.s.tasks.pop();
        let te = self.ev_task(targets.iter().map(|&x| json!({"ev": "tap", "subject": self.refv(x)})).collect());
        self.push(vec![te]);
        Ok(None)
    }

    /// カードの実行（601）。段階2-a: 通常のクリーチャー召喚（コスト軽減・進化・代替コストなどは無い札だけ）
    fn h_play(&mut self) -> R<Option<Value>> {
        let (cid, p, gen, face) = {
            let t = self.s.tasks.last().unwrap();
            (t["cid"].as_i64().unwrap(), t["player"].as_i64().unwrap(), t["gen"].as_i64().unwrap(), t.get("face").and_then(|v| v.as_i64()))
        };
        let (g, z) = {
            let c = &self.s.cards[cid as usize];
            (c.gen, c.zone.clone())
        };
        if g != gen || z == "bz" || z == "hold" {
            self.s.tasks.pop();
            return Ok(None);
        }
        let perm = self.is_perm(cid, face);
        let is_spell = !perm && !self.fdef(cid, face).types.iter().any(|t| t == "creature");
        let denied = if perm { !self.permits(cid, "generate") } else if is_spell { !self.permits(cid, "cast") } else { !self.permits(cid, "summon") || !self.permits(cid, "enter_bz") };
        if denied {
            self.s.tasks.pop();
            return Ok(None);
        }
        let has = |t: &Value, k: &str| t.get(k).is_some();
        let (free, st) = {
            let t = self.s.tasks.last().unwrap();
            (t["free"].as_bool().unwrap_or(false), t.get("st").and_then(|v| v.as_bool()).unwrap_or(false))
        };
        let kws = self.fdef(cid, face).keywords.clone();
        let sst_bonus = st && kws.iter().any(|k| k == "super_s_trigger") && self.zl("shield", p).is_empty();
        let broken = self.s.turn_counters.get(&format!("broken:{}", p)).and_then(|v| v.as_i64()).unwrap_or(0);
        let stp_bonus = st && kws.iter().any(|k| k == "s_trigger_plus") && self.s.active != p && broken >= 2;
        // ササゲール（破壊してコスト軽減）: 候補なし → 空の sac と sac_done を残す（コストを払わない実行では聞かない）
        if self.is_evo(cid, face) && !has(self.s.tasks.last().unwrap(), "evo") {
            // 通常の進化: 進化元を選ぶ（超無限墓地進化は墓地から好きな数）
            let srcs = self.evo_sources(cid, p, face);
            let (cnt, any) = { let d = self.fdef(cid, face); (d.evolve_count, d.evolve_any) };
            if (srcs.len() as i64) < cnt {
                self.s.tasks.pop();
                return Ok(None);
            }
            let opts: Vec<Value> = srcs.iter().map(|&c| self.card_option(c, None)).collect();
            let (mn, mx) = if any { (1, srcs.len()) } else { (cnt as usize, cnt as usize) };
            let ans = match self.ask(p, "choose_evo_source", opts, mn, mx) {
                Ask::Decision(d) => return Ok(Some(d)),
                Ask::Answer(x) => x,
            };
            let evo: Vec<Value> = ans.iter().map(|&i| self.refv(srcs[i])).collect();
            self.s.tasks.last_mut().unwrap()["evo"] = json!(evo);
        }
        if !free && !has(self.s.tasks.last().unwrap(), "sac_done") {
            let t = self.s.tasks.last_mut().unwrap();
            if !has(t, "sac") {
                t["sac"] = json!([]);
            }
            t["sac_done"] = json!(true);
        }
        if !free && !has(self.s.tasks.last().unwrap(), "tap_grant_done") {
            // 第904弾（Python と同じ）: ハイパーエナジーの付与の諮問。plain には付与が無いので、空の avail を残して済ませる
            let t = self.s.tasks.last_mut().unwrap();
            t["tap_grant_avail"] = json!([]);
            t["tap_grant_done"] = json!(true);
        }
        self.s.turn_counters.insert(format!("last_play_creature:{}", p), json!(if is_spell || perm { 0 } else { 1 }));
        if !free && !has(self.s.tasks.last().unwrap(), "cost_may_done") {
            self.s.tasks.last_mut().unwrap()["cost_may_done"] = json!(true);
        }
        if !free && !has(self.s.tasks.last().unwrap(), "paid_done") {
            let n_evo = self.s.tasks.last().unwrap().get("evo").and_then(|v| v.as_array()).map_or(0, |a| a.len()) as i64;
            let ecost = self.evo_cost(cid, face, n_evo);
            let choices = self.mana_choices_f(cid, p, face, ecost, 32);
            if choices.is_empty() {
                self.s.tasks.pop();
                return Ok(None);
            }
            let opts: Vec<Value> = choices
                .iter()
                .map(|ch| {
                    let mut names: Vec<String> = ch.iter().map(|&c| self.s.cards[c as usize].defn.clone()).collect();
                    names.sort();
                    json!({"key": format!("mana:{}", names.join(",")), "cids": ch})
                })
                .collect();
            let ans = match self.ask(p, "pay_mana", opts.clone(), 1, 1) {
                Ask::Decision(d) => return Ok(Some(d)),
                Ask::Answer(x) => x,
            };
            self.s.tasks.last_mut().unwrap()["summon_paid"] = opts[ans[0]]["cids"].clone();
            self.s.tasks.last_mut().unwrap()["paid_done"] = json!(true);
            // 第436弾（Python と同じ）: 支払いのマナタップは tap イベント。適用と誘発の収集を済ませてから後段へ進む
            let paid_evs: Vec<Value> = opts[ans[0]]["cids"].as_array().unwrap().iter()
                .map(|c| json!({"ev": "tap", "subject": self.refv(c.as_i64().unwrap())})).collect();
            if !paid_evs.is_empty() {
                let te = self.ev_task(paid_evs);
                self.push(vec![te]);
                return Ok(None);
            }
        }
        let paid: Vec<i64> = self.s.tasks.last().unwrap().get("summon_paid")
            .and_then(|v| v.as_array()).map(|a| a.iter().filter_map(|x| x.as_i64()).collect()).unwrap_or_default();
        let evo: Vec<Value> = self.s.tasks.last().unwrap().get("evo").and_then(|v| v.as_array()).cloned().unwrap_or_default();
        let via_card: Option<Value> = self.s.tasks.last().unwrap().get("via_card").cloned();
        // 第892弾（Python と同じ）: 実行の置換ゲート。plain の対戦に execute の置換は無いので、通過の印だけ残す
        self.s.turn_counters.insert(format!("exec_gate:{}:{}", cid, gen), json!(1));
        let (rush, abyss) = {
            let t = self.s.tasks.last().unwrap();
            (t.get("rush").and_then(|v| v.as_bool()).unwrap_or(false), t.get("abyss").and_then(|v| v.as_bool()).unwrap_or(false))
        };
        self.s.tasks.pop();
        // フォートE（Python 第168弾と同じ）: 召喚時にタップしたマナを種族のスナップショットつきで刻む
        let paid_snapshot: Vec<Value> = paid.iter()
            .map(|&c| json!({"ref": self.refv(c), "races": self.chars_json(c)["races"].clone()})).collect();
        // 保留状態へ（409, 601.1b）。gen は変えない
        let from_zone = self.s.cards[cid as usize].zone.clone();
        let owner = self.s.cards[cid as usize].owner as usize;
        let sh = self.shared(&from_zone);
        {
            let lst = self.s.zones.get_mut(from_zone.as_str()).unwrap();
            let idx = if sh { 0 } else { owner };
            if let Some(pos) = lst[idx].iter().position(|&x| x == cid) {
                lst[idx].remove(pos);
            }
        }
        self.note_deck(cid);
        self.s.cards[cid as usize].entered_from = from_zone.clone();   // 保留の前のゾーン（Python の _to_hold と同じ）
        self.s.cards[cid as usize].zone = "hold".to_string();
        self.s.hold.push(cid);
        if let Some(f) = face {
            self.s.cards[cid as usize].face = f;   // 実行する面（810.3）。保留中はその面として扱う
        }
        let r = self.refv(cid);
        if sst_bonus {
            self.s.cards[cid as usize].sst = true;
        }
        if stp_bonus {
            self.s.cards[cid as usize].stp = true;
        }
        let mut ev = if perm {
            json!({"ev": "move", "subject": r, "from": from_zone, "to": "bz", "reason": "put", "controller": p, "via": "generate", "unpaid": free})
        } else {
            json!({"ev": "move", "subject": r, "from": from_zone, "to": "bz", "reason": "summon", "controller": p, "unpaid": free})
        };
        if sst_bonus {
            ev["sst"] = json!(true);
        }
        if !evo.is_empty() {
            ev["stack_on"] = evo[0].clone();
            ev["evolution"] = json!(true);   // 進化として重ねた印（evolve_base レコードは進化の時だけ出す）
            if evo.len() > 1 {
                ev["stack_more"] = json!(evo[1..].to_vec());
            }
        }
        if stp_bonus {
            ev["stp"] = json!(true);
        }
        if !paid_snapshot.is_empty() {
            self.s.cards[cid as usize].summon_tapped = paid_snapshot.clone();
            if !is_spell && !perm {
                ev["summon_tapped"] = json!(paid_snapshot);
            }
        }
        if is_spell {
            // 呪文（Python と同じ）: 唱えた → 書かれた順に解決 → 最終段階として墓地へ（605.2f）
            let mut env = json!({"you": p, "self": r, "vars": {}});
            if st {
                env["in_st"] = json!(true);
            }
            if let Some(vc) = via_card.as_ref().filter(|v| !v.is_null()) {
                env["cast_via"] = vc.clone();
                env["cast_from"] = json!(from_zone);
            }
            let ops = json!(self.def(cid).spell.clone());
            let kc = format!("casts:{}", p);
            let nc = self.s.turn_counters.get(&kc).and_then(|v| v.as_i64()).unwrap_or(0) + 1;
            self.s.turn_counters.insert(kc, json!(nc));   // 第261弾: このターン唱えた呪文の数（Python と同じ）
            let mut cast_rec = json!({"ev": "cast", "player": p, "subject": r, "unpaid": free, "from": from_zone});   // from は第226弾
            let mut mv_rec = json!({"ev": "move", "subject": r, "from": from_zone, "to": self.def(cid).resolve_to.clone(), "reason": "resolve", "position": "top"});
            if st {
                cast_rec["via"] = json!("s_trigger");   // 第858弾: S・トリガーで唱えた印（解決後移動にも載せる）
                mv_rec["via"] = json!("s_trigger");
            }
            let cev = self.ev_task(vec![cast_rec]);
            let mv = self.ev_task(vec![mv_rec]);
            self.push(vec![cev, json!({"t": "effect", "ops": ops, "pc": 0, "env": env, "os": {}}), mv]);
            return Ok(None);
        }
        if rush && from_zone == "graveyard" && self.fdef(cid, face).types.iter().any(|t| t == "creature")
            && (self.def(cid).keywords.iter().any(|k| k == "abyss_rush") || abyss) {
            // アビスラッシュの付随処理: このターン、召喚酔いでもプレイヤーを攻撃できる。ターンの終わりに山札の下へ（遅延誘発。出る前に登録する）
            self.s.turn_counters.insert(format!("rush:{}", cid), json!(self.s.turn));
            let reg = json!({"t": "effect", "pc": 0, "env": {"you": p, "self": r.clone(), "vars": {}}, "os": {}, "ops": [
                {"op": "delayed_trigger", "when": {"event": "turn_end"},
                 "effect": [{"op": "move", "select": {"ref": "self_entered"}, "to": "deck", "reason": "put", "position": "bottom"}]}]});
            let t = self.ev_task(vec![ev]);
            self.push(vec![reg, t]);   // 遅延誘発の登録は移動イベントより先に処理する（Python は後に積んだ子タスクが先に動く）
            return Ok(None);
        }
        let t = self.ev_task(vec![ev]);
        self.push(vec![t]);
        Ok(None)
    }

    fn play_options(&self, p: i64) -> Vec<Value> {
        let mut out = vec![];
        for o in self.distinct_hand_options(p, "play") {
            let cid = o["cid"].as_i64().unwrap();
            for fi in self.face_list(cid) {
                if !self.can_play(cid, p, fi) {
                    continue;
                }
                match fi {
                    None => out.push(json!({"key": o["key"], "cid": cid, "name": self.def(cid).name})),
                    Some(f) => out.push(json!({"key": format!("{}:{}", o["key"].as_str().unwrap(), f), "cid": cid,
                        "name": self.fdef(cid, fi).name, "face": f})),
                }
            }
        }
        // アビスラッシュ等: 墓地から召喚できるカードも選択肢に出す（Python の _grave_summon_grant。許可は常在型の付与で得る）
        if self.rules.has_mods_out() {
            let mut seen: Vec<String> = vec![];
            for &cid in self.zl("graveyard", p).clone().iter() {
                let dn = self.s.cards[cid as usize].defn.clone();
                if seen.contains(&dn) || !self.def(cid).faces.is_empty() {
                    continue;
                }
                if !self.ce_lists(cid, "allow").iter().any(|x| x == "summon_from_graveyard")
                    && !self.granted_kw(cid).iter().any(|k| k == "abyss_rush") {
                    continue;
                }
                seen.push(dn.clone());
                if self.can_play(cid, p, None) {
                    let mut opt = json!({"key": format!("play:{}:rush", dn), "cid": cid, "name": self.def(cid).name, "rush": true});
                    if !self.def(cid).keywords.iter().any(|k| k == "abyss_rush") && self.granted_kw(cid).iter().any(|k| k == "abyss_rush") {
                        opt["abyss"] = json!(true);   // 他の札から与えられたアビスラッシュ（墓地にある間だけの付与なので、出す前に記録する）
                    }
                    out.push(opt);
                }
            }
        }
        out
    }

    /// 適正な進化元（801.1a）。evolve_zone（既定は自分のバトルゾーン、超無限墓地進化は墓地）のクリーチャーで evolve_from を満たすもの
    fn evo_sources(&self, cid: i64, p: i64, face: Option<i64>) -> Vec<i64> {
        let d = self.fdef(cid, face);
        let ef = d.evolve_from.clone().unwrap_or(json!({}));
        let pool = if d.evolve_zone == "bz" || d.evolve_zone.is_empty() { self.bz_tops(Some(p)) } else { self.zl(&d.evolve_zone, p).clone() };
        pool.into_iter().filter(|&c| c != cid && self.eff_types(c).iter().any(|t| t == "creature") && self.filter_ok(c, &ef).unwrap_or(false)).collect()   // 進化するカード自身は進化元にならない（Python の exclude=cid）
    }
    /// 進化元の数による軽減後のコスト（「コストは0以下にはならない」= 最低1）
    fn evo_cost(&self, cid: i64, face: Option<i64>, n: i64) -> Option<i64> {
        let d = self.fdef(cid, face);
        if d.cost_reduce_per_evo != 0 { Some((d.cost - n * d.cost_reduce_per_evo).max(1)) } else { None }
    }
    fn is_evo(&self, cid: i64, face: Option<i64>) -> bool {
        self.fdef(cid, face).types.iter().any(|t| t == "evolution")
    }

    /// クリーチャーでない永続物（タマシード）。実行（ジェネレート）してバトルゾーンに出る（Python の is_permanent）
    fn is_perm(&self, cid: i64, face: Option<i64>) -> bool {
        let t = &self.fdef(cid, face).types;
        t.iter().any(|x| x == "tamaseed" || x == "field") && !t.iter().any(|x| x == "creature")
    }

    /// ACEタマシード: 自分の、同じ文明のクリーチャーまたはタマシードがバトルゾーンに合計4つ以上ある（Python の _ace_active。定義の特性だけで数える）
    fn ace_active(&self, cid: i64) -> bool {
        let c = &self.s.cards[cid as usize];
        if c.zone != "bz" {
            return false;
        }
        let civs = self.def(cid).civs.clone();
        let mut n = 0;
        for &o in &self.s.zones["bz"][0] {
            let oc = &self.s.cards[o as usize];
            if oc.controller != c.controller {
                continue;
            }
            let od = self.def(o);
            if (od.types.iter().any(|t| t == "creature") || od.types.iter().any(|t| t == "tamaseed")) && od.civs.iter().any(|x| civs.contains(x)) {
                n += 1;
            }
        }
        n >= 4
    }
    /// 今のタイプ（Python の chars の types。ACEタマシードは、バトルゾーン以外では常に、バトルゾーンでは条件を満たす間クリーチャーでもある）
    fn eff_types(&self, cid: i64) -> Vec<String> {
        let d = self.def(cid);
        let mut t = d.types.clone();
        if d.ace && !t.iter().any(|x| x == "creature") && (self.s.cards[cid as usize].zone != "bz" || self.ace_active(cid)) {
            t.push("creature".to_string());
        }
        t
    }
    fn is_creature_now(&self, cid: i64) -> bool {
        self.eff_types(cid).iter().any(|t| t == "creature")
    }

    fn can_play(&self, cid: i64, p: i64, face: Option<i64>) -> bool {
        if self.is_perm(cid, face) {
            return self.permits(cid, "generate") && !self.mana_choices_f(cid, p, face, None, 1).is_empty();
        }
        if self.is_evo(cid, face) {
            if !self.permits(cid, "summon") || !self.permits(cid, "enter_bz") {
                return false;
            }
            let d = self.fdef(cid, face);
            let srcs = self.evo_sources(cid, p, face);
            if (srcs.len() as i64) < d.evolve_count {
                return false;
            }
            let n = if d.evolve_any { srcs.len() as i64 } else { d.evolve_count };
            return !self.mana_choices_f(cid, p, face, self.evo_cost(cid, face, n), 1).is_empty();
        }
        if !self.fdef(cid, face).types.iter().any(|t| t == "creature") {
            if !self.permits(cid, "cast") {
                return false;
            }
        } else if !self.permits(cid, "summon") || !self.permits(cid, "enter_bz") {
            return false;
        }
        !self.mana_choices_f(cid, p, face, None, 1).is_empty()
    }

    /// 攻撃の選択肢（最後はパス）
    fn attack_options(&self, a: i64) -> Vec<Value> {
        let turn = self.s.turn;
        let mut opts: Vec<Value> = vec![];
        for c in self.bz_tops(Some(a)) {
            let k = &self.s.cards[c as usize];
            if k.tapped {
                continue;
            }
            if k.entered_turn == turn && !self.permits(c, "attack_summoning_sick") {
                // 出たターンの召喚酔いだけが理由で、attack_creature の許可（辞書形）を持つなら、クリーチャーへの攻撃はできる（マッハファイター）
                if self.is_creature_now(c) && !self.attack_creature_allows(c).is_empty() {
                    let allows = self.attack_creature_allows(c);
                    let dfn = k.defn.clone();
                    for tc in self.bz_tops(Some(1 - a)) {
                        let ok = self.s.cards[tc as usize].tapped || allows.iter().any(|e| e["other"].get("tapped").map_or(false, |v| v == false) && self.filter_ok(tc, &e["other"]).unwrap_or(false));
                        if ok && self.permits(c, "attack_creature") && self.permits_vs(tc, "be_attacked", c) {
                            opts.push(json!({"key": format!("attack:{}:{}", dfn, self.s.cards[tc as usize].defn), "cid": c, "target": self.refv(tc)}));
                        }
                    }
                }
                // アビスラッシュ等で出たターンだけ、召喚酔いでもプレイヤーへの攻撃はできる（クリーチャーは不可）
                let rushed = self.s.turn_counters.get(&format!("rush:{}", c)).and_then(|v| v.as_i64()) == Some(turn) || self.player_rush(c);
                if rushed && self.is_creature_now(c) && self.permits(c, "attack_player") {
                    opts.push(json!({"key": format!("attack:{}:player", k.defn), "cid": c, "target": "player"}));
                }
                continue;
            }
            if !self.is_creature_now(c) {
                continue;   // クリーチャーでないもの（タマシードなど）は攻撃できない（Python の _can_attack）
            }
            let dfn = k.defn.clone();
            if self.permits(c, "attack_player") {
                opts.push(json!({"key": format!("attack:{}:player", dfn), "cid": c, "target": "player"}));
            }
            let allows = self.attack_creature_allows(c);
            for tc in self.bz_tops(Some(1 - a)) {
                let ok = self.s.cards[tc as usize].tapped || allows.iter().any(|e| e["other"].get("tapped").map_or(false, |v| v == false) && self.filter_ok(tc, &e["other"]).unwrap_or(false));
                if ok && self.permits(c, "attack_creature") && self.permits_vs(tc, "be_attacked", c) {
                    opts.push(json!({"key": format!("attack:{}:{}", dfn, self.s.cards[tc as usize].defn), "cid": c, "target": self.refv(tc)}));
                }
            }
        }
        opts.push(json!({"key": "pass"}));
        opts
    }

    fn st_attack(&mut self) -> R<Option<Value>> {
        let a = self.s.active;
        let opts = match self.answered_opts() { Some(o) => o, None => self.attack_options(a) };
        let ans = match self.ask(a, "attack", opts.clone(), 1, 1) {
            Ask::Decision(d) => return Ok(Some(d)),
            Ask::Answer(x) => x,
        };
        let o = opts[ans[0]].clone();
        if o["key"] == "pass" {
            self.step_done();
            return Ok(None);
        }
        self.s.turn_counters.insert("attacked", json!(true));
        let att = self.refv(o["cid"].as_i64().unwrap());
        self.push(vec![json!({"t": "attack", "attacker": att, "target": o["target"], "phase": 0, "cp": true})]);
        Ok(None)
    }

    fn window(&mut self, inner: Vec<Value>) -> Vec<Value> {
        self.s.seq += 1;
        let w = self.s.seq;
        let mut v = vec![json!({"t": "open_win", "win": w})];
        v.extend(inner);
        v.push(json!({"t": "resolve_pending", "win": w, "only_st": false}));
        v.push(json!({"t": "close_win"}));
        v
    }

    fn decl(player: i64, window: &str, rec: &Value) -> Value {
        json!({"t": "declare", "player": player, "window": window, "ctx": rec})
    }

    /// 使用宣言（603.2f）。手札で宣言する能力（zone: hand、group なし）だけ（Python の _declarable / h_declare と同じ）
    fn h_declare(&mut self) -> R<Option<Value>> {
        let (player, window, ctx) = {
            let t = self.s.tasks.last().unwrap();
            (t["player"].as_i64().unwrap(), t["window"].as_str().unwrap().to_string(), t["ctx"].clone())
        };
        let mut opts: Vec<Value> = vec![];
        let mut keys: Vec<String> = vec![];
        let hand: Vec<i64> = self.zl("hand", player).clone();
        for cid in hand {
            let defn = self.s.cards[cid as usize].defn.clone();
            // ツインパクトは各面の能力を面つきで（Python の playable_faces と同じ）
            let abil: Vec<(usize, Value, Option<i64>)> = {
                let d = &self.rules.cards[&defn];
                if d.faces.is_empty() {
                    d.abil.iter().cloned().enumerate().map(|(i, a)| (i, a, None)).collect()
                } else {
                    d.faces.iter().enumerate().flat_map(|(fi, f)| f.abil.iter().cloned().enumerate().map(move |(i, a)| (i, a, Some(fi as i64)))).collect()
                }
            };
            let env = json!({"you": player, "self": self.refv(cid), "event": ctx.clone(), "vars": {}});
            for (i, ab, face) in abil.iter() {
                let i = *i;
                if ab["kind"] != "declare" || ab.get("zone").and_then(|v| v.as_str()).unwrap_or("hand") != "hand" {
                    continue;
                }
                if !self.when_match(&ab["when"], &ctx, cid, player) {
                    continue;
                }
                if let Some(c) = ab.get("if") {
                    if !self.eval_cond(c, &env)? {
                        continue;
                    }
                }
                let key = format!("declare:{}:{}", defn, i);
                if keys.contains(&key) {
                    continue;
                }
                keys.push(key.clone());
                let mut o = json!({"key": key, "cid": cid, "ab": i});
                if let Some(f) = face {
                    o["face"] = json!(f);
                }
                opts.push(o);
            }
        }
        if opts.is_empty() {
            self.s.tasks.pop();
            return Ok(None);
        }
        let n = opts.len();
        let ans = match self.ask(player, &format!("declare_{}", window), opts.clone(), 0, n) {
            Ask::Decision(d) => return Ok(Some(d)),
            Ask::Answer(x) => x,
        };
        self.s.tasks.pop();
        let win = self.s.windows.last().copied().unwrap_or(0);
        for i in ans {
            let o = &opts[i];
            let cid = o["cid"].as_i64().unwrap();
            self.s.seq += 1;
            let mut p = json!({"pid": self.s.seq, "kind": "normal", "win": win, "controller": player, "src": self.refv(cid),
                "defn": self.s.cards[cid as usize].defn.clone(), "ab": o["ab"],
                "env": {"you": player, "self": self.refv(cid), "event": ctx.clone(), "vars": {}}});
            if let Some(f) = o.get("face") {
                p["face"] = f.clone();
            }
            self.s.pending.push(p);
        }
        Ok(None)
    }

    fn tset(&mut self, k: &str, v: Value) {
        self.s.tasks.last_mut().unwrap()[k] = v;
    }

    /// 攻撃ステップのサブステップ（506〜510）。ブロッカー・バトル置換・使用宣言は能力を持つカードだけなので plain では空振り
    fn h_attack(&mut self) -> R<Option<Value>> {
        let a = self.s.active;
        let (att, target, ph) = {
            let t = self.s.tasks.last().unwrap();
            (t["attacker"].clone(), t["target"].clone(), t["phase"].as_i64().unwrap())
        };
        if self.s.skip_rest {
            self.s.tasks.pop();
            self.expire("during_attack")?;
            return Ok(None);
        }
        if ph == 0 {
            if !self.s.tasks.last().unwrap().get("attack_cost_paid").map_or(false, |v| v.as_bool() == Some(true)) {
                self.tset("attack_cost_paid", json!(true));   // 第779弾: 攻撃コストの語彙は Rust 未移植（持つ札は未対応で Python へ）。コストなしの経路だけ同じ記録を残す
            }
            self.tset("phase", json!(1));
            let kd = format!("atk_decl:{}", a);
            let nd = self.s.turn_counters.get(&kd).and_then(|v| v.as_i64()).unwrap_or(0) + 1;
            self.s.turn_counters.insert(kd, json!(nd));   // 攻撃回数の制限用（第254弾。Python combat.py と同じ）
            let n = self.s.turn_counters.get("attack_no").and_then(|v| v.as_i64()).unwrap_or(0) + 1;
            self.s.turn_counters.insert("attack_no", json!(n));
            self.tset("ano", json!(n));
            self.s.turn_counters.insert("current_attack", json!(n));
            let rec = json!({"ev": "attack", "subject": att, "target": target, "controller": a});
            let e = self.ev_task(vec![rec.clone()]);
            self.push(vec![e, Self::decl(a, "attack", &rec)]);
            // 第190弾（Python と同じ）: 攻撃宣言のタップは tap イベント。後から積むので先に実行される
            if !self.s.cards[att[0].as_i64().unwrap() as usize].tapped {
                let te = self.ev_task(vec![json!({"ev": "tap", "subject": att})]);
                self.push(vec![te]);
            }
            return Ok(None);
        }
        if ph == 1 {
            self.tset("phase", json!(2));
            if self.alive(&att) {
                let rec = json!({"ev": "attack", "subject": att, "target": target, "controller": a});
                self.push(vec![Self::decl(1 - a, "attack", &rec)]);
            }
            return Ok(None);
        }
        if ph < 5 && (!self.alive(&att) || (target != "player" && !self.alive(&target))) {
            self.tset("phase", json!(5));
            return Ok(None);
        }
        if ph == 2 {
            // 攻撃先の変更（第171弾）: plain には変更の能力が無いので済みの印だけ付ける（Python と同じ状態）
            if self.s.tasks.last().unwrap().get("redirect_done").is_none() {
                self.tset("redirect_done", json!(true));
            }
            // 507 ブロッククリーチャー指定
            let attc = att[0].as_i64().unwrap();
            let mut blockers: Vec<i64> = self.bz_tops(Some(1 - a)).into_iter().filter(|&c| {
                !self.s.cards[c as usize].tapped && self.permits(c, "block") && self.is_creature_now(c) && self.permits_vs(attc, "be_blocked", c)
                    && json!([c, self.s.cards[c as usize].gen]) != target
            }).collect();
            let atk_flags = self.chars_json(attc);
            if target != "player" && atk_flags["unblockable_vs_creatures"] == true {
                blockers.clear();   // 第428弾: クリーチャーを攻撃するときブロックされない（ガードマンは残す）
            }
            let forced = !blockers.is_empty() && atk_flags["must_be_blocked"] == true;   // 第426弾: 可能ならブロックされる
            let guards: Vec<i64> = if target == "player" { vec![] } else {
                self.bz_tops(Some(1 - a)).into_iter().filter(|&c| {
                    !self.s.cards[c as usize].tapped && json!([c, self.s.cards[c as usize].gen]) != target && self.permits(c, "guardman")
                }).collect()
            };
            let mut opts: Vec<Value> = blockers.iter().map(|&c| self.card_option(c, None)).collect();
            for &c in &guards {
                opts.push(self.card_option(c, Some(format!("guard:{}", self.s.cards[c as usize].defn))));
            }
            if !forced {
                opts.push(json!({"key": "no_block"}));
            }
            let ans = match self.ask(1 - a, "block", opts.clone(), 1, 1) {
                Ask::Decision(d) => return Ok(Some(d)),
                Ask::Answer(x) => x,
            };
            self.tset("phase", json!(3));
            let o = opts[ans[0]].clone();
            if o["key"] != "no_block" {
                let c = o["cid"].as_i64().unwrap();
                let was_tapped = self.s.cards[c as usize].tapped;
                let r = self.refv(c);
                self.tset("target", r.clone());
                if o["key"].as_str().unwrap().starts_with("guard:") {
                    if !was_tapped {
                        let te = self.ev_task(vec![json!({"ev": "tap", "subject": r})]);
                        self.push(vec![te]);
                    }
                    return Ok(None);
                }
                self.tset("blocked", json!(true));
                let kb = format!("blk_decl:{}", 1 - a);
                let nb = self.s.turn_counters.get(&kb).and_then(|v| v.as_i64()).unwrap_or(0) + 1;
                self.s.turn_counters.insert(kb, json!(nb));   // ブロック回数の制限用（第254弾。Python と同じ）
                let rec = json!({"ev": "block", "subject": r, "attacker": att, "controller": 1 - a});
                let e = self.ev_task(vec![rec.clone()]);
                self.push(vec![e, Self::decl(a, "block", &rec), Self::decl(1 - a, "block", &rec)]);
                if !was_tapped {   // 第190弾: ブロック宣言のタップも tap イベント（block より先に実行）
                    let te = self.ev_task(vec![json!({"ev": "tap", "subject": r})]);
                    self.push(vec![te]);
                }
            }
            return Ok(None);
        }
        if ph == 3 {
            self.tset("phase", json!(4));
            if target != "player" {
                if self.s.tasks.last().unwrap().get("subbed").is_none() {
                    self.tset("subbed", json!([]));
                }
                let bs = json!({"ev": "battle_start", "subject": att, "opponent": target, "controller": a});
                let e = self.ev_task(vec![bs]);
                let mut ts = self.window(vec![e]);
                ts.push(json!({"t": "battle_run", "att": att, "tgt": target}));
                self.push(ts);
            }
            return Ok(None);
        }
        if ph == 4 {
            // ブロックされなかった時（第229弾。Python combat.py と同じ）: ブレイクの前に attack_unblocked を発火する
            let blocked = self.s.tasks.last().unwrap().get("blocked").and_then(|v| v.as_bool()).unwrap_or(false);
            let through = self.s.tasks.last().unwrap().get("through_fired").and_then(|v| v.as_bool()).unwrap_or(false);
            if target == "player" && !blocked && !through {
                self.tset("through_fired", json!(true));
                let e = self.ev_task(vec![json!({"ev": "attack_unblocked", "subject": att, "target": "player", "controller": a})]);
                self.push(vec![e]);
                return Ok(None);
            }
            // 509 ダイレクトアタック: 複数のブレイカー能力ならどれを使うか選ぶ
            let mut n = 1;
            if target == "player" && !self.zl("shield", 1 - a).is_empty() {
                let counts = self.break_opts(att[0].as_i64().unwrap());
                let opts: Vec<Value> = counts.iter().map(|n| json!({"key": format!("breaks:{}", n)})).collect();
                let ans = match self.ask(a, "choose_breaker", opts, 1, 1) {
                    Ask::Decision(d) => return Ok(Some(d)),
                    Ask::Answer(x) => x,
                };
                n = counts[ans[0]];
            }
            self.tset("phase", json!(5));
            if target == "player" {
                if !self.zl("shield", 1 - a).is_empty() {
                    if n > 0 {
                        self.push(vec![json!({"t": "break", "victim": 1 - a, "by": a, "count": n, "phase": 0, "in_effect": false, "breaker": att})]);
                    }
                } else {
                    self.game_lose(1 - a, "direct_attack");
                }
            }
            return Ok(None);
        }
        let end_fired = self.s.tasks.last().unwrap().get("end_fired").is_some();
        if !end_fired && self.s.result.is_none() {
            self.tset("end_fired", json!(true));
            let ano = self.s.tasks.last().unwrap().get("ano").cloned().unwrap_or(Value::Null);
            let broke = self.s.turn_counters.get(&format!("broke_in:{}", att[0].as_i64().unwrap())).cloned() == Some(ano);
            let e = self.ev_task(vec![json!({"ev": "attack_end", "subject": att, "target": target, "controller": a, "broke": broke, "blocked": self.s.tasks.last().unwrap().get("blocked").and_then(|v| v.as_bool()).unwrap_or(false)})]);
            self.push(vec![e]);
            return Ok(None);
        }
        self.s.tasks.pop();
        self.expire("during_attack")?;   // 510.2
        Ok(None)
    }

    /// 101.4 / 605.1: ターン・プレイヤーの待機中の効果から順に、1つずつ解決する（S・トリガー系・遅延は plain に無い）
    fn h_resolve_pending(&mut self) -> R<Option<Value>> {
        let (win, only_st) = {
            let t = self.s.tasks.last().unwrap();
            (t["win"].clone(), t["only_st"].as_bool().unwrap_or(false))
        };
        let here: Vec<Value> = self.s.pending.iter().filter(|p| p["win"] == win).cloned().collect();
        if here.iter().any(|p| p["kind"] != "normal" && p["kind"] != "strigger" && p["kind"] != "delayed") {
            return uns("pending kind");
        }
        let active = self.s.active;
        let st: Vec<Value> = here.iter().filter(|p| p["kind"] == "strigger").cloned().collect();
        let pool: Vec<Value> = if !st.is_empty() {
            let mine: Vec<Value> = st.iter().filter(|p| p["controller"] == json!(active)).cloned().collect();
            if mine.is_empty() { st } else { mine }
        } else if only_st {
            vec![]
        } else {
            let mine: Vec<Value> = here.iter().filter(|p| p["controller"] == json!(active)).cloned().collect();
            if mine.is_empty() { here } else { mine }
        };
        if pool.is_empty() {
            self.s.tasks.pop();
            return Ok(None);
        }
        let player = pool[0]["controller"].as_i64().unwrap();
        let opts: Vec<Value> = pool
            .iter()
            .map(|p| json!({"key": format!("pending:{}:{}:{}", p["kind"].as_str().unwrap(), p["defn"].as_str().unwrap(), p["ab"]), "pid": p["pid"]}))
            .collect();
        let ans = match self.ask(player, "order_pending", opts.clone(), 1, 1) {
            Ask::Decision(d) => return Ok(Some(d)),
            Ask::Answer(x) => x,
        };
        let pid = opts[ans[0]]["pid"].clone();
        let idx = self.s.pending.iter().position(|p| p["pid"] == pid).unwrap();
        let p = self.s.pending.remove(idx);
        if p["kind"] == "strigger" {
            if self.alive(&p["src"]) {
                let c = p["src"][0].as_i64().unwrap();
                let gen = self.s.cards[c as usize].gen;
                let mut t = json!({"t": "play", "cid": c, "player": player, "free": true, "phase": "start", "gen": gen, "st": true});
                if let Some(f) = p.get("face") {
                    t["face"] = f.clone();
                }
                self.push(vec![t]);
            }
            return Ok(None);
        }
        if p["kind"] == "delayed" {
            // 遅延誘発（603.6）: 効果だけを持つ。条件は無い
            let eff = p["effect"].clone();
            self.push(vec![json!({"t": "effect", "ops": eff, "pc": 0, "env": p["env"], "os": {}})]);
            return Ok(None);
        }
        let defn = p["defn"].as_str().unwrap().to_string();
        let ab = if let Some(inl) = p.get("inline") {
            inl.clone()   // 継続的効果で得た能力は pending 自身が持っている（Python と同じ）
        } else {
            let d = &self.rules.cards[&defn];
            let fd = match p.get("face").and_then(|v| v.as_i64()) { Some(f) if !d.faces.is_empty() => &d.faces[f as usize], _ => d };
            fd.abil[p["ab"].as_i64().unwrap() as usize].clone()
        };
        if let Some(cond) = ab.get("if") {
            if !self.eval_cond(cond, &p["env"])? {   // 条件は解決時に確認（603.4, 605.2a）
                return Ok(None);
            }
        }
        if ab.get("keyword").and_then(|v| v.as_str()) == Some("g_strike") && p.get("src").map_or(false, |v| !v.is_null()) {
            // 第807弾（Python と同じ）: 「G・ストライクを使った時」合成レコード（通し番号を進める）
            let ctrl = p["controller"].clone();
            let mut rec = json!({"ev": "g_strike_used", "subject": p["src"], "player": ctrl, "controller": ctrl});
            self.collect_triggers(&mut rec);
        }
        let eff = ab["effect"].clone();
        self.push(vec![json!({"t": "effect", "ops": eff, "pc": 0, "env": p["env"], "os": {}})]);
        Ok(None)
    }

    /// 効果の解釈（ops の1つずつ）。段階2-d の範囲: draw / may / tap・untap（自身）
    fn h_effect(&mut self) -> R<Option<Value>> {
        let (pc, n) = {
            let t = self.s.tasks.last().unwrap();
            (t["pc"].as_i64().unwrap() as usize, t["ops"].as_array().unwrap().len())
        };
        if pc >= n || self.s.result.is_some() {
            self.s.tasks.pop();
            return Ok(None);
        }
        let (op, env) = {
            let t = self.s.tasks.last().unwrap();
            (t["ops"][pc].clone(), t["env"].clone())
        };
        let mut deferred = false;
        match op["op"].as_str().unwrap_or("") {
            "modify" => {
                // 継続的効果（パワーの修整・このターンの間）。対象は解決時に固定（110.2e）
                let dur: String = match op.get("duration").and_then(|d| d.as_str()).unwrap_or("end_of_turn") {
                    "end_of_turn" => "end_of_turn".to_string(),
                    "during_attack" => "during_attack".to_string(),
                    "until_next_own_turn_start" => format!("until_turn_start:{}", env["you"].as_i64().unwrap()),
                    _ => return uns("modify duration"),
                };
                if op.get("dynamic").and_then(|v| v.as_bool()).unwrap_or(false) {
                    // 後から入ったカードにも及ぶ範囲指定。範囲は生成時に持ち主を固定してベイクする
                    let sel = &op["select"];
                    let you = env["you"].as_i64().unwrap();
                    let owner = match sel.get("owner").and_then(|v| v.as_str()).unwrap_or("you") {
                        "you" => json!(you), "opp" => json!(1 - you), "any" => json!("any"), _ => return uns("dynamic owner") };
                    self.s.seq += 1;
                    let src = env.get("self").and_then(|v| v.as_array()).map(|a| a[0].clone()).unwrap_or(Value::Null);
                    let ce = json!({"id": self.s.seq, "mod": op["mod"], "duration": dur, "controller": env["you"], "src": src,
                        "affected": Value::Null, "filter": {"zone": sel.get("zone").cloned().unwrap_or(json!("bz")), "owner": owner,
                        "filter": sel.get("filter").cloned().unwrap_or(json!({}))}});
                    self.s.continuous.push(ce);
                    let sba = self.sba_power_tasks();
                    if !sba.is_empty() {
                        self.defer(sba);
                        deferred = true;
                    }
                } else {
                    self.s.seq += 1;
                    let cids = match self.select(&op["select"], &env)? {
                        Ok(c) => c,
                        Err(d) => {
                            self.s.seq -= 1;
                            return Ok(Some(d));
                        }
                    };
                    let src = env.get("self").and_then(|v| v.as_array()).map(|a| a[0].clone()).unwrap_or(Value::Null);
                    let ce = json!({"id": self.s.seq, "mod": op["mod"], "duration": dur, "controller": env["you"], "src": src,
                        "affected": cids.iter().map(|&c| self.refv(c)).collect::<Vec<_>>()});
                    self.s.continuous.push(ce);
                    let sba = self.sba_power_tasks();
                    if !sba.is_empty() {
                        self.defer(sba);   // パワー0以下になったら、この効果の続きより先に破壊する（703.4c）
                        deferred = true;
                    }
                }
            }
            "mark" => {
                // 印を付ける（cond の marked で読む）。of_self・attack スコープは未対応
                if op.get("of_self").is_some() || !["game", "turn"].contains(&op.get("scope").and_then(|v| v.as_str()).unwrap_or("turn")) {
                    return uns("mark shape");
                }
                let name = op["name"].as_str().unwrap_or("").to_string();
                if op.get("scope").and_then(|v| v.as_str()) == Some("game") {
                    let k = format!("{}:{}", name, env["you"].as_i64().unwrap());
                    let n = self.s.game_counters.get(&k).and_then(|v| v.as_i64()).unwrap_or(0) + 1;
                    self.s.game_counters.insert(k, json!(n));
                } else {
                    let n = self.s.turn_counters.get(&name).and_then(|v| v.as_i64()).unwrap_or(0) + 1;
                    self.s.turn_counters.insert(name, json!(n));
                }
            }
            "invade" => {
                // 侵略: 手札にあるこのクリーチャーを、攻撃中のクリーチャーの上に重ねて出す（侵略先は効果の対象ではない）
                if op["onto"] != json!({"ref": "event.subject"}) {
                    return uns("invade shape");
                }
                let ontos = match self.select(&op["onto"], &env)? {
                    Ok(c) => c,
                    Err(d) => return Ok(Some(d)),
                };
                if let Some(&a) = ontos.first() {
                    let me = env["self"][0].as_i64().unwrap();
                    if self.permits(me, "enter_bz") && a != me {
                        let e = self.ev_task_env(vec![json!({"ev": "move", "subject": self.refv(me), "to": "bz", "reason": "put", "via": "invasion"})], &env);
                        let fix = json!({"t": "invade_fix", "cid": me, "onto": self.refv(a), "tapped": self.s.cards[a as usize].tapped});
                        self.defer(vec![e, fix]);
                        deferred = true;
                    }
                }
            }
            "break" => {
                // 効果でブレイクする（Python op_break）。player は被害者（既定 opp）、chooser はシールドを選ぶ側、st_first は S・トリガーを先に解決
                if op.as_object().unwrap().keys().any(|k| !["op", "player", "count", "st_first", "chooser"].contains(&*k)) {
                    return uns("break options");
                }
                let you = env["you"].as_i64().unwrap();
                let rel = |v: Option<&Value>, d: i64| -> R<i64> {
                    match v.and_then(|x| x.as_str()) { None => Ok(d), Some("you") => Ok(you), Some("opp") => Ok(1 - you), _ => uns("break player") }
                };
                let victim = rel(op.get("player"), 1 - you)?;
                let by = rel(op.get("chooser"), you)?;
                let cnt = match op.get("count") { Some(c) => self.eval_num(c, &env)?, None => 1 };
                let in_eff = env.get("in_st").and_then(|v| v.as_bool()).unwrap_or(false) || op.get("st_first").and_then(|v| v.as_bool()).unwrap_or(false);
                let mut t = json!({"t": "break", "victim": victim, "by": by, "count": cnt, "phase": 0, "in_effect": in_eff});
                if let Some(me) = env.get("self") {
                    if !me.is_null() && self.alive(me) {
                        let c = me[0].as_i64().unwrap();
                        if self.s.cards[c as usize].zone == "bz" && self.eff_types(c).iter().any(|x| x == "creature") {
                            t["breaker"] = me.clone();
                        }
                    }
                }
                self.defer(vec![t]);
                deferred = true;
            }
            "force_battle" => {
                // 選んだクリーチャー同士をバトルさせる（Python op_force_battle。a が攻撃側、b 省略時は a の先頭2体）
                let nc = |v: &Value| { let mut v = v.clone(); if let Some(o) = v.as_object_mut() { o.remove("count"); } v };
                let aa = self.candidates_ro(&nc(&op["a"]), &env)?;
                let pair = if op.get("b").map_or(false, |b| !b.is_null()) {
                    let bb = self.candidates_ro(&nc(&op["b"]), &env)?;
                    if !aa.is_empty() && !bb.is_empty() { Some((aa[0], bb[0])) } else { None }
                } else if aa.len() >= 2 { Some((aa[0], aa[1])) } else { None };
                if let Some((x, y)) = pair {
                    if x != y && self.s.cards[x as usize].zone == "bz" && self.s.cards[y as usize].zone == "bz" {
                        // defer と同じく pc を進めてから、バトルのタスク列を直接積む（battle_run を挟むと1ステップ多くなる）
                        let t = self.s.tasks.last_mut().unwrap();
                        t["pc"] = json!(t["pc"].as_i64().unwrap() + 1);
                        t["os"] = json!({});
                        let (rx, ry) = (self.refv(x), self.refv(y));
                        self.battle(&rx, &ry)?;
                        deferred = true;
                    }
                }
            }
            "swap" => {
                // 入れ替える（701.26）。out をバトルゾーンから手札へ、in（ref 指定）をバトルゾーンへ。入ったものは出たもののタップ状態を引き継ぐ
                if op.get("out_to").is_some() || op["in"].get("ref").is_none() {
                    return uns("swap shape");
                }
                let outs = match self.select(&op["out"], &env)? {
                    Ok(c) => c,
                    Err(d) => return Ok(Some(d)),
                };
                let ins = self.candidates_ro(&op["in"], &env)?;
                if !outs.is_empty() && !ins.is_empty() {
                    let (o, i) = (outs[0], ins[0]);
                    if self.permits(i, "enter_bz") {
                        let oref = self.refv(o);
                        let e = self.ev_task_env(vec![json!({"ev": "move", "subject": oref, "to": "hand", "reason": "return"})], &env);
                        let swap_in = json!({"t": "swap_in", "out": oref, "out_gen_next": self.s.cards[o as usize].gen + 1,
                            "in": self.refv(i), "tapped": self.s.cards[o as usize].tapped, "env": env});
                        self.defer(vec![e, swap_in]);
                        deferred = true;
                    }
                }
            }
            "delayed_trigger" => {
                // 遅延誘発型能力を作る（603.6。エンジンの内部用。作られた後に起きたイベントだけを見る）
                if op["when"].get("subject").is_some() || op.get("duration").is_some() || op.get("once").is_some() {
                    return uns("delayed_trigger shape");
                }
                self.s.seq += 1;
                let id = self.s.seq;
                self.s.delayed.push(json!({"id": id, "controller": env["you"], "when": op["when"], "effect": op["effect"],
                    "env": {"you": env["you"], "self": env["self"], "vars": env["vars"].clone()},
                    "duration": "end_of_turn", "once": true}));
            }
            "flip" => {
                // 裏返す／表に戻す（select 無し＝このカード自身。バトルゾーンにある時だけ。イベントは作らない）
                if op.get("select").is_some() {
                    return uns("flip select");
                }
                if self.alive(&env["self"]) {
                    let c = env["self"][0].as_i64().unwrap() as usize;
                    if self.s.cards[c].zone == "bz" {
                        self.s.cards[c].flipped = op.get("to").and_then(|v| v.as_bool()).unwrap_or(true);
                    }
                }
            }
            "flip_down" => {
                // 裏向きにする（水晶武装）。マナは無色として払い、シールドは表向きを戻す。イベントは作らない
                let cids = match self.select(&op["select"], &env)? {
                    Ok(c) => c,
                    Err(d) => return Ok(Some(d)),
                };
                for c in cids {
                    let k = &mut self.s.cards[c as usize];
                    if k.zone == "mana" {
                        k.face_down = true;
                    } else if k.zone == "shield" {
                        k.face_up = false;
                    }
                }
            }
            "play_free" => {
                // コストを支払わずに召喚する／唱える（112.3g）。ツインパクトは選択条件が呪文だけなら呪文面、他はクリーチャー面
                let cids = match self.select(&op["select"], &env)? {
                    Ok(c) => c,
                    Err(d) => return Ok(Some(d)),
                };
                let mut want: Vec<String> = op["select"].get("filter").and_then(|f| f.get("types")).and_then(|v| v.as_array())
                    .map(|a| a.iter().filter_map(|x| x.as_str().map(String::from)).collect()).unwrap_or_default();
                if let Some(fc) = op.get("face").and_then(|v| v.as_str()).filter(|f| *f == "spell" || *f == "creature") {
                    want = vec![fc.to_string()];   // ツインパクトの面を明示（ラスト・バーストの「呪文側」。Python op_play_free と同じ）
                }
                let you = env["you"].as_i64().unwrap();
                let mut ts = vec![];
                for c in cids.clone() {
                    let mut t = json!({"t": "play", "cid": c, "player": you, "free": true, "phase": "start", "gen": self.s.cards[c as usize].gen});
                    if let Some(sr) = env.get("self").filter(|v| !v.is_null()) {
                        t["via_card"] = sr.clone();   // 第902弾（Python と同じ）: 能力で無料で唱えた経路の印
                    }
                    let faces = &self.defs[c as usize].faces;
                    if !faces.is_empty() {
                        let mut f = 0;
                        if want.iter().any(|x| x == "spell") && !want.iter().any(|x| x == "creature") {
                            if let Some(i) = faces.iter().position(|fd| fd.types.iter().any(|x| x == "spell")) {
                                f = i;
                            }
                        }
                        t["face"] = json!(f);
                    }
                    ts.push(t);
                }
                if let Some(name) = op.get("as").and_then(|v| v.as_str()) {
                    ts.push(json!({"t": "bind", "env": env, "name": name, "cids": cids, "zone": "bz"}));
                }
                if !ts.is_empty() {
                    self.defer(ts);
                    deferred = true;
                }
            }
            "use_cip" => {
                // 選んだカードの「出た時」の能力を1つ使う（Python の op_use_cip。効果の self は選んだカードに移る。条件 if は見ない）
                let cids = match self.select(&op["select"], &env)? {
                    Ok(c) => c,
                    Err(d) => return Ok(Some(d)),
                };
                let is_cip = |ab: &Value| ab["kind"] == "trigger" && ab["when"]["event"] == "move"
                    && ab["when"]["to"] == "bz" && ab["when"]["subject"] == "self";
                fn uses_cip(x: &Value) -> bool {
                    match x {
                        Value::Obj(m) => m.get("op").map_or(false, |v| v == "use_cip") || m.values().any(uses_cip),
                        Value::Arr(a) => a.iter().any(uses_cip),
                        _ => false,
                    }
                }
                let mut cands: Vec<(i64, usize, Value)> = vec![];
                for &c in &cids {
                    if self.s.cards[c as usize].zone == "bz" {
                        if !self.s.cards[c as usize].seals.is_empty() {
                            continue;   // 封印されたクリーチャーの能力は機能しない（Python の abilities と同じ）
                        }
                        let ctrl = self.s.cards[c as usize].controller;
                        if !self.granted_triggers(c, ctrl, &self.refv(c)).is_empty() {
                            return uns("use_cip: granted trigger");   // 付与された誘発は添字の扱いが違うので Python に任せる
                        }
                    }
                    for (i, ab) in self.def(c).abil.iter().enumerate() {
                        if ["sst", "stp", "dswitch", "sforce", "accel", "fort_e", "odrive"].iter().any(|g| ab.get(*g).map_or(false, |v| !v.is_null() && v != false)) {
                            return uns("gated ability");
                        }
                        if is_cip(ab) && !uses_cip(&ab["effect"]) {
                            cands.push((c, i, ab.clone()));
                        }
                    }
                }
                if !cands.is_empty() {
                    let mut opts: Vec<Value> = cands.iter()
                        .map(|(c, i, _)| json!({"key": format!("cip:{}:{}", self.s.cards[*c as usize].defn, i), "cid": c, "ab": i})).collect();
                    if op.get("optional").and_then(|v| v.as_bool()).unwrap_or(false) {
                        opts.push(json!({"key": "none"}));
                    }
                    let you = env["you"].as_i64().unwrap();
                    let a = match self.ask(you, "use_cip", opts, 1, 1) {
                        Ask::Decision(d) => return Ok(Some(d)),
                        Ask::Answer(x) => x,
                    };
                    if a[0] < cands.len() {
                        let (c, _, ab) = &cands[a[0]];
                        let mut e2 = env.clone();
                        e2["self"] = self.refv(*c);
                        e2["event"] = Value::Null;
                        e2["vars"] = json!({});
                        self.defer(vec![json!({"t": "effect", "ops": ab["effect"], "pc": 0, "env": e2, "os": {}})]);
                        deferred = true;
                    }
                }
            }
            "end_turn" => {
                // ターンの残りをとばす（今の効果の解決は最後まで行う）
                self.s.skip_rest = true;
            }
            "win" => {
                let you = env["you"].as_i64().unwrap();
                let w = match op.get("player").and_then(|v| v.as_str()).unwrap_or("you") { "you" => you, "opp" => 1 - you, _ => return uns("win player") };
                self.s.result = Some(json!({"winner": w, "reason": "effect", "turn": self.s.turn}));
                // Python は置換の instead に積んだ効果タスクと実行中のタスクが同じオブジェクト。対局がここで終わると
                // 残ったタスクが digest に出るので、写しの pc も進めておく
                if env.get("capture").is_some() {
                    let ops = self.s.tasks.last().unwrap()["ops"].clone();
                    for t in self.s.tasks.iter_mut().rev() {
                        if t["t"] == "event" && t["applying"].as_bool().unwrap_or(false) {
                            for e in t["instead"].as_array_mut().unwrap() {
                                if e["ops"] == ops && e["env"] == env && e["pc"] == json!(pc) {
                                    e["pc"] = json!(pc + 1);
                                }
                            }
                            break;
                        }
                    }
                }
            }
            "draw" => {
                let cnt = op.get("count").and_then(|v| v.as_i64()).unwrap_or(1);
                let you = env["you"].as_i64().unwrap();
                let ps: Vec<i64> = match op.get("player").and_then(|v| v.as_str()).unwrap_or("you") {
                    "you" => vec![you],
                    "opp" => vec![1 - you],
                    "each" => {
                        let a = self.s.active;
                        vec![a, 1 - a]
                    }
                    _ => return uns("draw player"),
                };
                let mut ch = vec![];
                for p in ps {
                    for _ in 0..cnt {
                        ch.push(self.ev_task_env(vec![json!({"ev": "draw", "player": p})], &env));
                    }
                }
                self.defer(ch);
                deferred = true;
            }
            "if" => {
                if op.as_object().unwrap().keys().any(|k| !["op", "cond", "then", "else"].contains(&*k)) {
                    return uns("if options");
                }
                let br = if self.eval_cond(&op["cond"], &env)? { op.get("then") } else { op.get("else") };
                let ops = br.cloned().unwrap_or(json!([]));
                let child = json!({"t": "effect", "ops": ops, "pc": 0, "env": env, "os": {}});
                self.defer(vec![child]);
                deferred = true;
            }
            "repeat" => {
                if op.get("over").is_some() || op.get("times").is_none() {
                    return uns("repeat over");
                }
                let n = self.eval_num(&op["times"], &env)?;
                let kids: Vec<Value> = (0..n).map(|_| json!({"t": "effect", "ops": op["body"], "pc": 0, "env": env, "os": {}})).collect();
                if !kids.is_empty() {
                    self.defer(kids);
                    deferred = true;
                }
            }
            "modal" => {
                // 「次のうちいずれか count 個を選ぶ」（repeat なし）: 異なるモードを選び、書かれた順に解決する
                if op.get("unchosen_only").is_some() || op.get("player").is_some() {
                    return uns("modal options");
                }
                let repeat = op.get("repeat").and_then(|v| v.as_bool()).unwrap_or(false);
                let n = op.get("count").and_then(|v| v.as_i64()).unwrap_or(1);
                let modes = op["modes"].as_array().cloned().unwrap_or_default();
                {
                    let os = &mut self.s.tasks.last_mut().unwrap()["os"];
                    if os.get("picked").is_none() {
                        os["picked"] = json!([]);
                    }
                }
                let you = env["you"].as_i64().unwrap();
                let opts: Vec<Value> = (0..modes.len()).map(|i| json!({"key": format!("mode:{}", i)})).collect();
                let ans: Vec<usize> = if repeat {
                    // 1つずつ n 回選び（同じものも可）、選んだ順に解決する（Python の op_modal と同じ。選んだ分は os.picked に残す）
                    loop {
                        let have = self.s.tasks.last().unwrap()["os"]["picked"].as_array().unwrap().len() as i64;
                        if have >= n {
                            break;
                        }
                        match self.ask(you, "choose_mode", opts.clone(), 1, 1) {
                            Ask::Decision(d) => return Ok(Some(d)),
                            Ask::Answer(x) => {
                                self.s.tasks.last_mut().unwrap()["os"]["picked"].as_array_mut().unwrap().push(json!(x[0]));
                            }
                        }
                    }
                    self.s.tasks.last().unwrap()["os"]["picked"].as_array().unwrap().iter().map(|v| v.as_u64().unwrap() as usize).collect()
                } else {
                    let mut a = match self.ask(you, "choose_mode", opts, n as usize, n as usize) {
                        Ask::Decision(d) => return Ok(Some(d)),
                        Ask::Answer(x) => x,
                    };
                    a.sort();
                    a
                };
                let kids: Vec<Value> = ans.iter().map(|&i| json!({"t": "effect", "ops": modes[i], "pc": 0, "env": env, "os": {}})).collect();
                if !kids.is_empty() {
                    self.defer(kids);
                    deferred = true;
                }
            }
            "may" => {
                if op.get("label").is_some() || op.get("player").is_some() || op.get("else").is_some() {
                    return uns("may options");
                }
                let you = env["you"].as_i64().unwrap();
                let ans = match self.ask(you, "yes_no", vec![json!({"key": "yes"}), json!({"key": "no"})], 1, 1) {
                    Ask::Decision(d) => return Ok(Some(d)),
                    Ask::Answer(x) => x,
                };
                if ans[0] == 0 {
                    let child = json!({"t": "effect", "ops": op["body"], "pc": 0, "env": env, "os": {}});
                    self.defer(vec![child]);
                    deferred = true;
                }
            }
            k @ ("tap" | "untap") => {
                let cids = match self.select(&op["select"], &env)? {
                    Ok(c) => c,
                    Err(d) => return Ok(Some(d)),
                };
                // フリーズ等: 次の持ち主のターンのはじめにアンタップしない印（Python の op_tap と同じく、タップの出来事より先に付ける）
                if k == "tap" && op.get("no_untap_next").and_then(|v| v.as_bool()).unwrap_or(false) {
                    for &c in &cids {
                        self.s.cards[c as usize].no_untap_next = true;
                    }
                }
                if !cids.is_empty() {
                    let evs: Vec<Value> = cids.iter().map(|&c| json!({"ev": k, "subject": self.refv(c)})).collect();
                    let e = self.ev_task_env(evs, &env);
                    self.defer(vec![e]);
                    deferred = true;
                }
            }
            "move" => {
                let to = op["to"].as_str().unwrap_or("");
                if !["hand", "graveyard", "mana", "deck", "shield", "bz"].contains(&to) {
                    return uns(format!("move to {}", to));
                }
                let mut cids = match self.select(&op["select"], &env)? {
                    Ok(c) => c,
                    Err(d) => return Ok(Some(d)),
                };
                let pos = op.get("position").and_then(|v| v.as_str()).unwrap_or("top");
                if op.get("order").and_then(|v| v.as_str()) == Some("shuffle") && cids.len() > 1 {
                    // 動かす集合だけをシャッフルしてから置く（Python の op_move と同じ Fisher-Yates）
                    for i in (1..cids.len()).rev() {
                        let j = self.s.rng_below((i + 1) as u64) as usize;
                        cids.swap(i, j);
                    }
                }
                if op.get("order").and_then(|v| v.as_str()) == Some("choose") && to == "deck" {
                    let names: std::collections::BTreeSet<String> = cids.iter().map(|&c| self.s.cards[c as usize].defn.clone()).collect();
                    if names.len() > 1 {
                        let opts: Vec<Value> = cids.iter().map(|&c| self.card_option_look(c)).collect();
                        let n = cids.len();
                        let a = match self.ask(env["you"].as_i64().unwrap(), "order_cards", opts, n, n) {
                            Ask::Decision(d) => return Ok(Some(d)),
                            Ask::Answer(x) => x,
                        };
                        cids = a.iter().map(|&i| cids[i]).collect();
                        if pos == "top" {
                            cids.reverse();   // 1枚ずつ一番上に置かれるので、最後に置いたものが一番上になる
                        }
                    }
                }
                let tapped = op.get("tapped").and_then(|v| v.as_bool()).unwrap_or(false);
                // 効果でシールドを手札に加える時は、S・トリガー等の使用宣言ができる（113.6。Python と同じく break タスクで）
                let shield_out: Vec<i64> = if to == "hand" { cids.iter().copied().filter(|&c| self.s.cards[c as usize].zone == "shield").collect() } else { vec![] };
                let mut owners: Vec<i64> = vec![];
                for &c in &shield_out {
                    let o = self.s.cards[c as usize].controller;
                    if !owners.contains(&o) {
                        owners.push(o);
                    }
                }
                owners.sort_by_key(|&o| (o != self.s.active, o));
                let in_st = env.get("in_st").and_then(|v| v.as_bool()).unwrap_or(false);
                let out_tasks: Vec<Value> = owners.iter().map(|&o| {
                    let cs: Vec<i64> = shield_out.iter().copied().filter(|&c| self.s.cards[c as usize].controller == o).collect();
                    let mut bt = json!({"t": "break", "victim": o, "by": env["you"], "count": cs.len(), "phase": 1, "chosen": cs,
                           "in_effect": in_st, "reason": op["reason"], "fire_break": false});
                    if let Some(sv) = op.get("strigger") {
                        bt["strigger"] = sv.clone();   // S・トリガーの印（off: この移動で手札に加わるカードは宣言できない。Python と同じ）
                    }
                    bt
                }).collect();
                let evs: Vec<Value> = cids
                    .iter()
                    .filter(|c| !shield_out.contains(c))
                    .map(|&c| {
                        let mut e = json!({"ev": "move", "subject": self.refv(c), "to": to, "reason": op["reason"], "position": pos});
                        if let Some(sv) = op.get("strigger") {
                            e["strigger"] = sv.clone();
                        }
                        if op.get("face_up").and_then(|v| v.as_bool()).unwrap_or(false) {
                            e["face_up"] = json!(true);
                        }
                        if tapped {
                            e["tapped"] = json!(true);
                        }
                        e
                    })
                    .collect();
                let bind: Vec<Value> = match op.get("as").and_then(|v| v.as_str()) {
                    Some(name) => vec![json!({"t": "bind", "env": env, "name": name, "cids": cids, "zone": to})],
                    None => vec![],
                };
                if evs.is_empty() && out_tasks.is_empty() {
                    if let Some(name) = op.get("as").and_then(|v| v.as_str()) {
                        let t = self.s.tasks.last_mut().unwrap();
                        if !t["env"]["vars"].is_object() {
                            t["env"]["vars"] = json!({});
                        }
                        t["env"]["vars"][name] = json!([]);
                        let env0 = env.clone();
                        self.write_shared_var(&env0, name, &vec![]);   // Python は env を親子の効果で共有する
                    }
                } else {
                    let mut tasks: Vec<Value> = if to == "bz" {
                        evs.into_iter().map(|e| self.ev_task_env(vec![e], &env)).collect()   // バトルゾーンへ複数枚は1枚ずつ（409.1e）
                    } else if !evs.is_empty() {
                        vec![self.ev_task_env(evs, &env)]
                    } else {
                        vec![]
                    };
                    if to != "bz" {
                        tasks.extend(out_tasks);
                    }
                    tasks.extend(bind);
                    self.defer(tasks);
                    deferred = true;
                }
            }
            "choose" => {
                if op.get("reveal").is_some() {
                    return uns("choose reveal");
                }
                let cids = match self.select(&op["select"], &env)? {
                    Ok(c) => c,
                    Err(d) => return Ok(Some(d)),
                };
                let refs: Vec<Value> = cids.iter().map(|&c| self.refv(c)).collect();
                let name = op["as"].as_str().unwrap_or("").to_string();
                // Python は子の効果と env の辞書を共有する。同じ env（値が等しいもの）を持つタスクすべてに書く
                let old = self.s.tasks.last().unwrap()["env"].clone();
                self.write_shared_var(&old, &name, &refs);
            }
            "shuffle" => {
                let you = env["you"].as_i64().unwrap();
                let p = match op.get("player").and_then(|v| v.as_str()).unwrap_or("you") {
                    "you" => you,
                    "opp" => 1 - you,
                    _ => return uns("shuffle player"),
                };
                let zone = op.get("zone").and_then(|v| v.as_str()).unwrap_or("deck");
                let n = self.s.pub_len();
                let turn = self.s.turn;
                self.s.r#pub.push(json!({"n": n, "turn": turn, "kind": "shuffle", "viewers": [0, 1], "player": p, "zone": zone}));
                let len = self.s.zones[zone][p as usize].len();
                for i in (1..len).rev() {
                    let j = self.s.rng_below((i + 1) as u64) as usize;
                    self.s.zones.get_mut(zone).unwrap()[p as usize].swap(i, j);
                }
            }
            other => return uns(format!("op {}", other)),
        }
        if !deferred {
            let t = self.s.tasks.last_mut().unwrap();
            t["pc"] = json!(pc as i64 + 1);
            t["os"] = json!({});
        }
        Ok(None)
    }

    /// t の次の op を children が終わった後に回す（書かれた順に解決する 605.2c）
    /// Python は env の辞書を親子の効果（と置換の instead リスト）で共有する。同じ env（値が等しいもの）を持つ
    /// スタック上の効果と、イベントタスクの instead に残った子すべてに変数を書く
    fn write_shared_var(&mut self, old: &Value, name: &str, refs: &Vec<Value>) {
        fn put(t: &mut Value, name: &str, refs: &Vec<Value>) {
            if !t["env"]["vars"].is_object() {
                t["env"]["vars"] = json!({});
            }
            t["env"]["vars"][name] = json!(refs.clone());
        }
        for t in self.s.tasks.iter_mut() {
            if t.get("env") == Some(old) {
                put(t, name, refs);
            }
            if let Some(ins) = t.get_mut("instead").and_then(|v| v.as_array_mut()) {
                for e in ins.iter_mut() {
                    if e.get("env") == Some(old) {
                        put(e, name, refs);
                    }
                }
            }
        }
    }

    fn defer(&mut self, children: Vec<Value>) {
        let t = self.s.tasks.last_mut().unwrap();
        t["pc"] = json!(t["pc"].as_i64().unwrap() + 1);
        t["os"] = json!({});
        self.push(children);
    }

    /// 誘発チェック（Python 版 _collect_triggers の、バトルゾーンの「出た時」「攻撃する時」だけを扱う版）
    fn collect_triggers(&mut self, rec: &mut Value) {
        self.s.ev_seq += 1;
        rec["_eid"] = json!(self.s.ev_seq);
        let win = self.s.windows.last().copied().unwrap_or(0);
        // 発生源（Python 版 _collect_triggers と同じ並び）: バトルゾーン → 他のゾーンで働く誘発の札 → 離れたカード自身（LKI）
        let mut sources: Vec<(i64, Option<Value>)> = self.bz_tops(None).into_iter().map(|c| (c, None)).collect();
        let rules = self.rules.clone();   // 定義は Arc の共有のまま借りて読む（能力の JSON を複製しない）
        for z in &rules.zt_zones {
            for p in 0..2i64 {
                for &c in self.zl(z, p) {
                    if self.def(c).zt {
                        sources.push((c, None));
                    }
                }
            }
        }
        let lki = rec.get("lki").cloned().filter(|v| !v.is_null());
        if let Some(l) = &lki {
            let subj = rec["subject"][0].as_i64().unwrap();
            let lz = l["zone"].as_str().unwrap_or("");
            if lz == "bz" && rec.get("to").and_then(|v| v.as_str()) != Some("bz") {
                sources.push((subj, Some(l.clone())));
            } else if lz != "bz" && self.s.cards[subj as usize].zone != lz {
                sources.push((subj, Some(l.clone())));
            }
        }
        // mod.gain などで誘発型能力を得ている札があり得るか（無ければ付与の走査を丸ごと省く）
        let any_gain = self.any_gain();
        let ev_kind = rec["ev"].as_str().unwrap_or("").to_string();
        for (src, lsrc) in sources {
            if lsrc.is_none() && !(any_gain && self.s.cards[src as usize].zone == "bz")
                && !self.defs[src as usize].has_trigger_on(&ev_kind) {
                continue;   // この出来事で誘発する能力を定義に持たず、付与でも得ていない
            }
            let (defn, zone, ctrl, sref, face) = match &lsrc {
                Some(l) => (l["defn"].as_str().unwrap().to_string(), l["zone"].as_str().unwrap().to_string(),
                            l["controller"].as_i64().unwrap(), l["ref"].clone(), l["face"].as_i64().unwrap_or(-1)),
                None => {
                    let c = &self.s.cards[src as usize];
                    (c.defn.clone(), c.zone.clone(), c.controller, json!([src, c.gen]), c.face)
                }
            };
            // Python の _trigger_abs: 面が決まっていればその面、面未定のツインパクトは各面の能力を面つきで
            let mut abs: Vec<(i64, Cow<Value>, Option<i64>, bool)> = {
                let d = &rules.cards[&defn];
                if d.faces.is_empty() {
                    d.abil.iter().enumerate().map(|(i, a)| (i as i64, Cow::Borrowed(a), None, false)).collect()
                } else if face >= 0 {
                    d.faces[face as usize].abil.iter().enumerate().map(|(i, a)| (i as i64, Cow::Borrowed(a), Some(face), false)).collect()
                } else {
                    d.faces.iter().enumerate().flat_map(|(fi, f)| f.abil.iter().enumerate().map(move |(i, a)| (i as i64, Cow::Borrowed(a), Some(fi as i64), false))).collect()
                }
            };
            if any_gain && lsrc.is_none() && zone == "bz" {
                // mod.gain で得た誘発型能力（Python の abilities() と同じ負の添字。inline で持たせる）
                let gface = if self.rules.cards[&defn].faces.is_empty() { None } else if face >= 0 { Some(face) } else { None };
                for (ni, gab) in self.granted_triggers(src, ctrl, &sref) {
                    abs.push((ni, Cow::Owned(gab), gface, true));
                }
            }
            for (i, ab, ab_face, inline) in abs {
                if ab["kind"] != "trigger" || ab.get("zone").and_then(|v| v.as_str()).unwrap_or("bz") != zone {
                    continue;
                }
                if !self.when_match(&ab["when"], rec, src, ctrl) {
                    continue;
                }
                let env = json!({"you": ctrl, "self": sref, "event": rec.clone(), "vars": {}});
                if lsrc.is_none() {
                    if let Some(cond) = ab.get("if") {
                        // 誘発条件つきの能力は誘発時にも条件を見る（603.4）。離れた時の誘発は解決時だけ
                        if !self.eval_cond(cond, &json!({"you": ctrl, "self": sref, "event": rec.clone(), "vars": {}})).unwrap_or(false) {
                            continue;
                        }
                    }
                }
                if ab.get("first_time").and_then(|v| v.as_bool()).unwrap_or(false) {
                    // 「各ターン、はじめて〜した時」: その出来事がこのターン最初に起きた時だけ誘発する（同名カード・同能力で共有。Python と同じ鍵）
                    let key = format!("first:{}:{}:{}:{}", ctrl, defn, ab_face.map_or(String::new(), |f| f.to_string()), i);
                    let eid = rec["_eid"].clone();
                    // Python は seen をリストで持つ（アバレチェーン2度目対応）。形を合わせる
                    let seen_list: Vec<Value> = match self.s.turn_counters.get(&key) {
                        Some(Value::Arr(a)) => (**a).clone(),
                        Some(v) => vec![v.clone()],
                        None => vec![],
                    };
                    if !seen_list.contains(&eid) {
                        if !seen_list.is_empty() {
                            continue;
                        }
                        let mut nl = seen_list;
                        nl.push(eid);
                        self.s.turn_counters.insert(key, Value::Array(nl));
                    }
                }
                self.s.seq += 1;
                let mut p = json!({"pid": self.s.seq, "kind": "normal", "win": win, "controller": ctrl, "src": sref, "defn": defn, "ab": i,
                    "env": env});
                if let Some(f) = ab_face {
                    p["face"] = json!(f);
                }
                if inline {
                    p["inline"] = ab.as_ref().clone();   // 継続的効果で得た能力は能力そのものを持たせる（Python と同じ）
                }
                self.s.pending.push(p);
                // 第270弾（Python と同じ）: 自身の出た時能力が誘発したことを trigger イベントとして発表する
                let w = &ab["when"];
                let subj_ok = w.get("subject").map_or(true, |v| v.is_null() || v == "self");
                if lsrc.is_none() && w["event"] == "move" && w["to"] == "bz" && subj_ok
                    && rec.get("subject").map_or(false, |v| !v.is_null())
                    && src == rec["subject"][0].as_i64().unwrap_or(-1) {
                    let mut trig = json!({"ev": "trigger", "subject": sref, "controller": ctrl,
                        "player": ctrl, "defn": defn, "ab": i, "ability": ab.as_ref(),
                        "from": rec.get("from").cloned().unwrap_or(Value::Null), "to": "bz",
                        "reason": rec.get("reason").cloned().unwrap_or(Value::Null)});
                    if let Some(f) = ab_face {
                        trig["face"] = json!(f);
                    }
                    self.collect_triggers(&mut trig);
                }
            }
        }
        // 遅延誘発型能力（603.6）: 作られた後に起きたイベントだけを見る
        let dls: Vec<Value> = self.s.delayed.clone();
        for dl in dls {
            let dsrc = dl["env"]["self"].get(0).and_then(|v| v.as_i64()).unwrap_or(-1);
            if self.when_match(&dl["when"], rec, dsrc, dl["controller"].as_i64().unwrap_or(0)) {
                self.s.seq += 1;
                let mut env = dl["env"].clone();
                env["event"] = rec.clone();
                self.s.pending.push(json!({"pid": self.s.seq, "kind": "delayed", "win": win, "controller": dl["controller"],
                    "src": Value::Null, "defn": "", "ab": -1, "env": env, "effect": dl["effect"], "delayed": dl["id"]}));
                if dl["once"].as_bool().unwrap_or(true) {
                    self.s.delayed.retain(|x| x["id"] != dl["id"]);
                }
            }
        }
    }

    /// affects セレクタが対象カードに当たるか（Python の _subject_match、base=印刷特性）
    fn subject_match(&self, aff: &Value, cid: i64, you: i64, selfref: &Value) -> bool {
        self.subject_match_o(aff, cid, you, selfref, "you")
    }
    /// owner を省いた時の扱い（default_owner）を指定する版
    fn subject_match_o(&self, aff: &Value, cid: i64, you: i64, selfref: &Value, default_owner: &str) -> bool {
        if aff.get("other").and_then(|v| v.as_bool()).unwrap_or(false)
            && selfref.get(0).and_then(|v| v.as_i64()) == Some(cid) {
            return false;   // other: 発生源自身は対象外（Python と同じ）
        }
        let c = &self.s.cards[cid as usize];
        let zone = aff.get("zone").and_then(|v| v.as_str()).unwrap_or("bz");
        if c.zone != zone {
            return false;
        }
        match aff.get("owner").map_or(default_owner, |v| v.as_str().unwrap_or("you")) {
            "you" => if c.controller != you { return false; },
            "opp" => if c.controller == you { return false; },
            _ => {}
        }
        if let Some(f) = aff.get("filter") {
            let env = json!({"you": you, "self": selfref, "vars": {}});
            match self.bake_filter(f, &env) {
                Ok(bf) => match self.filter_ok(cid, &bf) { Ok(true) => {}, _ => return false },
                Err(_) => return false,
            }
        }
        true
    }

    /// 能力を与える効果（継続的効果の gain / add_from、バトルゾーン・シールドゾーンの札の常在型 gain）が今あるか。
    /// false なら granted_triggers は必ず空
    fn any_gain(&self) -> bool {
        self.s.continuous.iter().any(|ce| ce["mod"].get("gain").is_some() || ce.get("add_from").map_or(false, |v| !v.is_null()))
            || self.s.zones["bz"].iter().chain(self.s.zones["shield"].iter()).flatten().any(|&c| self.def(c).has_gain())
    }

    /// mod.gain で得た誘発型能力の一覧（Python の abilities(cid, "trigger") の負の添字つき部分と同じ並び・番号）
    fn granted_triggers(&self, cid: i64, ctrl: i64, sref: &Value) -> Vec<(i64, Value)> {
        let mut out: Vec<(i64, Value)> = vec![];
        let mut k: i64 = 0;
        // 継続的効果（期間つき）の gain と add_from（ダイナモ）
        for ce in &self.s.continuous {
            if let Some(gain) = ce["mod"].get("gain").and_then(|v| v.as_array()) {
                for ab in gain {
                    k += 1;
                    if ab["kind"] == "trigger" && self.ce_applies(ce, cid) {
                        out.push((-k, ab.clone()));
                    }
                }
            }
            if let Some(src) = ce.get("add_from") {
                if !src.is_null() && src[0].as_i64().unwrap_or(cid) != cid && self.alive(src) && self.ce_applies(ce, cid) {
                    for ab in &self.def(src[0].as_i64().unwrap()).abil {
                        if ab.get("keyword").and_then(|v| v.as_str()) != Some("dynamo") && ab["kind"] == "trigger" {
                            k += 1;
                            out.push((-k, ab.clone()));
                        }
                    }
                }
            }
        }
        // 自分自身への常在型の gain（第240弾）
        for ab in &self.def(cid).abil {
            if ab["kind"] == "static" && ab.get("affects").and_then(|v| v.as_str()) == Some("self") {
                if let Some(gain) = ab["mod"].get("gain").and_then(|v| v.as_array()) {
                    let ok = match ab.get("if") { None => true, Some(c) => self.eval_cond(c, &json!({"you": ctrl, "self": sref, "vars": {}})).unwrap_or(false) };
                    if ok {
                        for gab in gain {
                            if gab["kind"] == "trigger" {
                                k += 1;
                                out.push((-k, gab.clone()));
                            }
                        }
                    }
                }
            }
        }
        // バトルゾーンの発生源からの gain
        for &gsrc in &self.s.zones["bz"][0] {
            if self.s.cards[gsrc as usize].top_of >= 0 || !self.def(gsrc).has_gain() {
                continue;
            }
            let gctrl = self.s.cards[gsrc as usize].controller;
            for ab in &self.def(gsrc).abil {
                if ab["kind"] != "static" || ab.get("zone").and_then(|v| v.as_str()).unwrap_or("bz") != "bz" {
                    continue;
                }
                let gain = match ab["mod"].get("gain").and_then(|v| v.as_array()) { Some(g) => g, None => continue };
                let aff = &ab["affects"];
                if aff.as_str() == Some("self") || !aff.is_object() {
                    continue;
                }
                if aff.get("zone").and_then(|v| v.as_str()).unwrap_or("bz") != "bz" {
                    continue;
                }
                let gref = self.refv(gsrc);
                let env = json!({"you": gctrl, "self": gref, "vars": {}});
                let ok = self.subject_match(aff, cid, gctrl, &gref)
                    && match ab.get("if") { None => true, Some(c) => self.eval_cond(c, &env).unwrap_or(false) };
                if ok {
                    for gab in gain {
                        if gab["kind"] == "trigger" {
                            k += 1;
                            out.push((-k, gab.clone()));
                        }
                    }
                }
            }
        }
        // シールドゾーンの発生源からの gain（zone: shield の常在型だけ）
        for p in 0..2usize {
            for &gsrc in &self.s.zones["shield"][p] {
                if !self.def(gsrc).has_gain() {
                    continue;
                }
                let gctrl = self.s.cards[gsrc as usize].controller;
                for ab in &self.def(gsrc).abil {
                    if ab["kind"] != "static" || ab.get("zone").and_then(|v| v.as_str()) != Some("shield") {
                        continue;
                    }
                    let gain = match ab["mod"].get("gain").and_then(|v| v.as_array()) { Some(g) => g, None => continue };
                    let aff = &ab["affects"];
                    if aff.as_str() == Some("self") || !aff.is_object() {
                        continue;
                    }
                    if aff.get("zone").and_then(|v| v.as_str()).unwrap_or("bz") != "bz" {
                        continue;
                    }
                    let gref = self.refv(gsrc);
                    let env = json!({"you": gctrl, "self": gref, "vars": {}});
                    let ok = self.subject_match(aff, cid, gctrl, &gref)
                        && match ab.get("if") { None => true, Some(c) => self.eval_cond(c, &env).unwrap_or(false) };
                    if ok {
                        for gab in gain {
                            if gab["kind"] == "trigger" {
                                k += 1;
                                out.push((-k, gab.clone()));
                            }
                        }
                    }
                }
            }
        }
        out
    }

    /// 誘発条件の照合（Python 版 _match_when の、event / from / to / reason / player / subject: self の部分）
    fn when_match(&self, w: &Value, rec: &Value, src: i64, ctrl: i64) -> bool {
        if w["event"] != rec["ev"] {
            return false;
        }
        for k in ["from", "to", "reason"] {
            if let Some(wv) = w.get(k) {
                match wv.as_array() {
                    Some(l) => {
                        if !l.contains(rec.get(k).unwrap_or(&Value::Null)) {
                            return false;
                        }
                    }
                    None => {
                        if rec.get(k) != Some(wv) {
                            return false;
                        }
                    }
                }
            }
        }
        if rec["ev"] == "move" && rec.get("from").map_or(false, |v| v == "bz") && rec.get("to").map_or(false, |v| v == "bz")
            && w.get("from").is_some() && w.get("to").is_none() {
            return false;
        }
        if let Some(tw) = w.get("target").and_then(|v| v.as_str()) {
            // 攻撃先: player（シールドも含む）か creature（Python の _match_when と同じ）
            if (rec.get("target").map_or(false, |v| v == "player")) != (tw == "player") {
                return false;
            }
        }
        if let Some(u) = w.get("unpaid").and_then(|v| v.as_bool()) {
            if rec.get("unpaid").and_then(|v| v.as_bool()).unwrap_or(false) != u {
                return false;
            }
        }
        if let Some(pl) = w.get("player").and_then(|v| v.as_str()) {
            let want = if pl == "you" { ctrl } else { 1 - ctrl };
            if rec.get("player").and_then(|v| v.as_i64()) != Some(want) {
                return false;
            }
        }
        if let Some(sw) = w.get("subject") {
            if let Some(ow) = sw.get("owner").and_then(|v| v.as_str()) {
                // 持ち主だけの指定（バトルゾーン以外から動いたカード。Python の whitelist が保証する）: 今のコントローラーで見る
                let want = if ow == "you" { ctrl } else { 1 - ctrl };
                // バトルゾーンから動いた時は動く前のコントローラー（Python の _match_when は from が bz の時だけ lki を渡す）
                let from_bz = rec.get("from").and_then(|v| v.as_str()) == Some("bz") && rec.get("lki").map_or(false, |l| !l.is_null());
                match rec.get("subject").and_then(|s| s[0].as_i64()) {
                    Some(_) if ow == "any" => {}   // 持ち主を問わない（Python の _subject_match と同じ）
                    Some(c) if (if from_bz { rec["lki"]["controller"].as_i64() == Some(want) } else { self.s.cards[c as usize].controller == want }) => {}
                    _ => return false,
                }
                // subject のいるゾーン（出た時・攻撃した時だけ。lki を使わないので今のゾーンで見る）
                if let Some(z) = sw.get("zone").and_then(|v| v.as_str()) {
                    let c = rec["subject"][0].as_i64().unwrap();
                    if z != "any" && self.s.cards[c as usize].zone != z {
                        return false;
                    }
                }
                // 「他の」（other）: 能力を持つ札自身は除く（Python の _subject_match と同じ）
                if sw.get("other").and_then(|v| v.as_bool()).unwrap_or(false) && rec["subject"][0].as_i64() == Some(src) {
                    return false;
                }
                // 観測型: 出た／攻撃した札が filter に合うか（Python の _subject_match と同じ。現在の特性で見る。式を含まない filter だけが来る）
                // バトルゾーンから動いた時は動く前の特性（lki の chars）で見る（Python は lki を渡す。whitelist が種類・文明・種族だけに絞る）
                if let Some(f) = sw.get("filter") {
                    let c = rec["subject"][0].as_i64().unwrap();
                    let ok = if from_bz { Self::filter_ok_chars(&rec["lki"]["chars"], f) } else { self.filter_ok(c, f).unwrap_or(false) };
                    if !ok {
                        return false;
                    }
                }
            } else if sw.is_object() {
                // 持ち主を問わない観測型（ブレイクしたクリーチャーが filter に合うか）
                match rec.get("subject").and_then(|s| s[0].as_i64()) {
                    Some(c) => {
                        if let Some(f) = sw.get("filter") {
                            if !self.filter_ok(c, f).unwrap_or(false) {
                                return false;
                            }
                        }
                    }
                    None => return false,
                }
            } else if rec.get("subject").map_or(true, |s| s[0].as_i64() != Some(src)) {
                // subject: self
                return false;
            }
        }
        if let Some(tw) = w.get("top") {
            // 進化で重ねられたカード（evolve_base レコードの top）。top: self なら「このクリーチャーが上に置かれた時」（第658弾。Python 版 _match_when と対）
            let t = match rec.get("top") {
                Some(t) => t,
                None => return false,
            };
            if tw.as_str() == Some("self") {
                if t[0].as_i64() != Some(src) {
                    return false;
                }
            } else if tw.is_object() {
                let tc = match t[0].as_i64() {
                    Some(c) => c,
                    None => return false,
                };
                if let Some(ow) = tw.get("owner").and_then(|v| v.as_str()) {
                    let want = if ow == "you" { ctrl } else { 1 - ctrl };
                    if self.s.cards[tc as usize].controller != want {
                        return false;
                    }
                }
                if let Some(f) = tw.get("filter") {
                    if !self.filter_ok(tc, f).unwrap_or(false) {
                        return false;
                    }
                }
            }
        }
        if let Some(we) = w.get("was_evolution").and_then(|v| v.as_bool()) {
            // 移動直前に進化クリーチャーだったか（第695弾。Python 版 _match_when と対）: was_under の有無で判定
            let has = rec.get("was_under").map_or(false, |u| u.as_array().map_or(false, |a| !a.is_empty()));
            if has != we {
                return false;
            }
        }
        true
    }

    /// chars の JSON（lki に載せる。Python 版 _chars_calc の、能力が自身への単純な常在型だけの札の結果）
    /// 探索の葉の評価に使う数（Python の search.leaf_eval._evaluate が読む欄だけ）:
    /// [相手のシールド, 自分のクリーチャーのブレイク数の和, 自分の山札, マナ, 手札, 自分の場の数, 相手の山札]
    pub fn eval_feats(&self, me: i64) -> Vec<i64> {
        let opp = 1 - me;
        let mine = self.bz_tops(Some(me));
        let mut breaks = 0;
        for &c in &mine {
            if self.is_creature_now(c) {
                breaks += self.def(c).breaks.iter().copied().chain(self.granted_breaks(c)).max().unwrap_or(1).max(1);   // 特性の breaks だけを求める
            }
        }
        vec![self.zl("shield", opp).len() as i64, breaks, self.zl("deck", me).len() as i64, self.zl("mana", me).len() as i64,
             self.zl("hand", me).len() as i64, mine.len() as i64, self.zl("deck", opp).len() as i64]
    }

    /// ループ検出の骨格の材料（Python の engine.loop.abstract が読む欄だけ。並べ替え・文字列化・ハッシュは Python 側）
    /// 区域の札の id（Python の s.zones[z][owner] と同じ並び。zl と違い共有扱いの区域でも持ち主の欄をそのまま返す）
    pub fn zone_ids(&self, z: &str, owner: i64) -> Vec<i64> {
        self.s.zones[z][owner as usize].clone()
    }

    /// 札の定義名と、下にある札の定義名（並べ替え済み）
    pub fn card_sig(&self, cid: i64) -> (String, Vec<String>) {
        let k = &self.s.cards[cid as usize];
        let mut u: Vec<String> = k.under.iter().map(|&c| self.s.cards[c as usize].defn.clone()).collect();
        u.sort();
        (k.defn.clone(), u)
    }

    /// 区域の札の定義名（route_goal.count 用。top なら場の札の下にある札を除く）
    pub fn zone_names(&self, z: &str, owner: i64, top: bool) -> Vec<String> {
        let cids = &self.s.zones[z][owner as usize];
        let below: std::collections::HashSet<i64> = if top && z == "bz" {
            cids.iter().flat_map(|&c| self.s.cards[c as usize].under.iter().copied()).collect()
        } else { Default::default() };
        cids.iter().filter(|c| !below.contains(c)).map(|&c| self.s.cards[c as usize].defn.clone()).collect()
    }

    pub fn skel_raw(&self) -> Value {
        let name = |c: i64| self.s.cards[c as usize].defn.clone();
        let turn = self.s.turn;
        let bz: Vec<Value> = self.bz_tops(None).iter().map(|&c| {
            let k = &self.s.cards[c as usize];
            json!([k.controller, k.defn, k.tapped, k.entered_turn == turn, k.under.iter().map(|&u| name(u)).collect::<Vec<_>>()])
        }).collect();
        let cont: Vec<Value> = self.s.continuous.iter().map(|ce| {
            let names: Vec<String> = ce["affected"].as_array().map(|a| a.iter().filter(|r| self.alive(r))
                .map(|r| name(r[0].as_i64().unwrap())).collect()).unwrap_or_default();
            json!([ce["mod"], ce["duration"], names, ce.get("filter").cloned().unwrap_or(Value::Null)])
        }).collect();
        let tasks: Vec<Value> = self.s.tasks.iter().map(|t| json!([t["t"], t.get("phase").cloned().unwrap_or(Value::Null),
            t.get("pc").cloned().unwrap_or(Value::Null), t.get("i").cloned().unwrap_or(Value::Null), t.get("sub").cloned().unwrap_or(Value::Null)])).collect();
        let mut zones = crate::val::Map::new();
        for (z, zd) in &self.rules.zones {
            if zd.shared || z == "hold" {
                continue;
            }
            zones.insert(z.clone(), json!([self.zl(z, 0).iter().map(|&c| name(c)).collect::<Vec<_>>(),
                                           self.zl(z, 1).iter().map(|&c| name(c)).collect::<Vec<_>>()]));
        }
        let mut bundles = vec![];
        let mut under_n = vec![];
        let mut mana_un = vec![];
        for p in 0..2i64 {
            bundles.push(Value::Array(self.zl("shield", p).iter().filter(|&&c| !self.s.cards[c as usize].under.is_empty())
                .map(|&c| json!([name(c), self.s.cards[c as usize].under.iter().map(|&u| name(u)).collect::<Vec<_>>()])).collect()));
            under_n.push(self.zl("shield", p).iter().map(|&c| self.s.cards[c as usize].under.len()).sum::<usize>());
            mana_un.push(self.zl("mana", p).iter().filter(|&&c| !self.s.cards[c as usize].tapped).count());
        }
        json!({"active": self.s.active, "step": self.s.step, "turn": turn, "bz": bz,
            "pending": self.s.pending.iter().map(|p| json!([p["kind"], p["defn"], p["ab"], p["controller"], p["win"]])).collect::<Vec<_>>(),
            "cont": cont, "hold": self.s.hold.iter().map(|&c| name(c)).collect::<Vec<_>>(), "tasks": tasks,
            "waiting": self.s.waiting.clone(), "delayed": self.s.delayed.clone(), "step_mods": self.s.step_mods.clone(),
            "zones": zones, "bundles": bundles, "under": under_n, "mana_untapped": mana_un,
            "mana": (0..2i64).flat_map(|p| self.zl("mana", p).iter().map(|&c| json!([name(c), self.s.cards[c as usize].tapped])).collect::<Vec<_>>()).collect::<Vec<_>>(),
            "bz_n": [self.s.zones["bz"][0].len(), self.s.zones["bz"][1].len()]})
    }

    /// パワー（印刷パワー＋継続的効果の修整）
    fn power(&self, cid: i64) -> i64 {
        let mut p = self.def(cid).power;
        if !self.def(cid).power_if.is_empty() && self.s.cards[cid as usize].zone == "bz" {
            let env = json!({"you": self.s.cards[cid as usize].controller, "self": self.refv(cid), "vars": {}});
            for (c, n) in &self.def(cid).power_if {
                self.static_depth.set(self.static_depth.get() + 1);
                let ok = self.eval_cond(c, &env).unwrap_or(false);
                self.static_depth.set(self.static_depth.get() - 1);
                if ok {
                    p += n;
                }
            }
        }
        if !self.def(cid).power_when.is_empty() && self.s.cards[cid as usize].zone == "bz" {
            let me = self.refv(cid);
            for pw in &self.def(cid).power_when {
                p += self.power_when_amount(pw, &me);
            }
        }
        if !self.s.continuous.is_empty() {
            for ce in &self.s.continuous {
                if ce["mod"].get("power").is_some() && self.ce_applies(ce, cid) {
                    let pw = &ce["mod"]["power"];
                    if let Some(a) = pw.get("amount").and_then(|v| v.as_i64()) {
                        // 「〜ひとつにつき +N」: 影響を受ける札のコントローラーから見て、計算のたびに数える（Python の _chars_calc の env_self と同じ）
                        let env = json!({"you": self.s.cards[cid as usize].controller, "self": self.refv(cid), "vars": {}});
                        p += a * self.candidates_ro(&pw["count"], &env).map(|v| v.len() as i64).unwrap_or(0);
                    } else {
                        p += pw.as_i64().unwrap_or(0);
                    }
                }
            }
        }
        p
    }

    /// 相手フィルタ（opponent_filter）に相手が合うか。相手が無い（None）なら合わない
    fn opp_ok(&self, f: &Value, opp: Option<i64>) -> bool {
        match opp {
            None => false,
            // Python の _battle_bonus と同じく、相手の今の特性（与えられたキーワードを含む）で見る
            Some(o) => self.filter_ok(o, f).unwrap_or(false),
        }
    }

    /// 攻撃中／ブロック中／攻撃されている間だけのパワー修整（Python の _power_when。count 無し）
    fn power_when_amount(&self, pw: &Value, me: &Value) -> i64 {
        let when = pw["when"].as_str().unwrap_or("");
        let amount = pw["amount"].as_i64().unwrap_or(0);
        let has_f = pw.get("opponent_filter").is_some();
        let mut hit = false;
        for t in &self.s.tasks {
            if t["t"] != "attack" {
                continue;
            }
            if when == "not_attacking" {
                if has_f || t["attacker"] == *me {
                    return 0;
                }
                hit = true;
                continue;
            }
            let opp: Option<i64> = if when == "attacking" {
                if t["attacker"] != *me {
                    continue;
                }
                t["target"].as_array().and_then(|a| a[0].as_i64())
            } else if when == "attacked" {
                // 攻撃対象のクリーチャーである間だけ。相手は攻撃クリーチャー
                if t["target"] != *me {
                    continue;
                }
                t["attacker"].as_array().and_then(|a| a[0].as_i64())
            } else {
                if !(t.get("blocked").map_or(false, |b| b == true) && t["target"] == *me) {
                    continue;
                }
                t["attacker"].as_array().and_then(|a| a[0].as_i64())
            };
            if has_f && !self.opp_ok(&pw["opponent_filter"], opp) {
                continue;
            }
            hit = true;
            break;
        }
        if when == "not_attacking" {
            hit = true;
        }
        if hit { amount } else { 0 }
    }

    /// バトル中だけのパワー修整（Python の _battle_bonus。自身の無条件・count 無しのもの）
    fn battle_bonus(&self, cid: i64, attacking: bool, opp: i64) -> i64 {
        let mut t = 0;
        for bp in &self.def(cid).battle_power {
            if bp.get("only").map_or(false, |o| o == "attacking") && !attacking {
                continue;
            }
            if bp.get("opponent_filter").is_some() && !self.opp_ok(&bp["opponent_filter"], Some(opp)) {
                continue;
            }
            t += bp["amount"].as_i64().unwrap_or(0);
        }
        t
    }

    fn battle_indestructible(&self, cid: i64, opp: i64) -> bool {
        let d = self.def(cid);
        d.battle_ind
            || d.battle_ind_filters.iter().any(|f| self.opp_ok(f, Some(opp)))
            || (d.battle_ind_blocking
                && self.s.tasks.iter().any(|t| {
                    t["t"] == "attack"
                        && t.get("blocked").map_or(false, |b| b == true)
                        && t["target"] == self.refv(cid)
                }))
    }

    fn chars_json(&self, cid: i64) -> Value {
        let d = self.def(cid);
        let power = self.power(cid);
        let in_bz = self.s.cards[cid as usize].zone == "bz";
        let (mut allow, mut deny, mut bo): (Vec<String>, Vec<String>, Vec<i64>) =
            if in_bz { (d.allow.clone(), d.deny.clone(), d.breaks.clone()) }
            else if self.s.cards[cid as usize].zone == "shield" { (d.shield_allow.clone(), vec![], vec![]) }   // シールドゾーンで働く自身への許可
            else { (vec![], vec![], vec![]) };
        if in_bz {
            deny.extend(self.cond_deny(cid, None));
        }
        if !self.s.continuous.is_empty() {
            allow.extend(self.ce_lists(cid, "allow"));
            deny.extend(self.ce_lists(cid, "deny"));
        }
        if self.rules.has_mods_out() {
            allow.extend(self.out_lists(cid, "allow"));
            deny.extend(self.out_lists(cid, "deny"));
        }
        deny.extend(self.kw_lists(cid, "deny"));
        let deny: Vec<Value> = (if in_bz { d.deny_x.clone() } else { vec![] }).into_iter().chain(deny.iter().map(|x| json!(x))).collect();

        let mut gk = self.granted_kw(cid);
        if self.s.cards[cid as usize].zone == "shield" && !d.shield_allow_if.is_empty() && !d.keywords.iter().any(|k| k == "s_trigger") {
            // 条件つきの S・トリガー付与（邪侵入）: 条件を満たす間は特性にも現れる（Python の chars の grant）
            let env = json!({"you": self.s.cards[cid as usize].controller, "self": self.refv(cid), "vars": {}});
            self.static_depth.set(self.static_depth.get() + 1);
            let ok = d.shield_allow_if.iter().any(|c| self.eval_cond(c, &env).unwrap_or(false));
            self.static_depth.set(self.static_depth.get() - 1);
            if ok {
                gk.push("s_trigger".to_string());
                if !allow.iter().any(|x| x == "s_trigger") {
                    allow.push("s_trigger".to_string());
                }
            }
        }
        if self.s.cards[cid as usize].zone == "graveyard" && gk.iter().any(|k| k == "abyss_rush") {
            allow.push("summon_from_graveyard".to_string());   // アビスラッシュの常在型（墓地で働く許可）
        }
        if in_bz {
            bo.extend(self.granted_breaks(cid));
        }
        let breaks = bo.iter().copied().max().unwrap_or(1).max(1);
        let mut kw = d.keywords.clone();
        kw.extend(gk);
        kw.sort();
        kw.dedup();
        // 欄の大半は決まった既定値なので、ひな形を写して変わる欄だけ書く（json! で毎回組み立てるより速い。中身は Python core.py の chars と同じ）
        static BASE: std::sync::OnceLock<Map> = std::sync::OnceLock::new();
        let mut m = BASE.get_or_init(|| {
            let mut b = json!({"power": 0, "cost": 0, "civs": null, "types": null, "races": null, "keywords": null, "name": null, "names": null, "allow": null, "deny": null,
                "require": [], "breaks": 1, "break_opts": null, "breaks_add": 0, "pay_cost": 0, "sac_reduce": 0, "sac_gated": [], "opt_reduce": null, "cost_may": [], "no_leave": [], "cross_reduce": [],
                "must_be_attacked": false, "must_be_attacked_first": false, "must_be_blocked": false, "unblockable_vs_creatures": false, "must_be_chosen": false, "must_attack_creature": false,
                "must_attack_creature_first": false, "battle_indestructible": false, "battle_indestructible_blocking": false, "battle_indestructible_filters": [],
                "win_all_battles": false, "indestructible": false, "crystal_soul": 0, "mana_number": null, "ignore_cannot_attack": null, "s_back": null,
                "evo_reduce": 0, "evo_reduce_min": 0, "evo_gated": [], "player_rush": false});
            // 追加の欄（第877・887・815弾ほか）
            let extra = json!({"must_be_chosen_max_bundle": false, "negate_cost_reduction": false, "reveal_hand": false, "mana_producer": false,
                "enters_untapped": false, "grant_alt_cost": [], "ignore_effects_from": null, "battle_by_cost": false, "declared_cost_reduce": [], "grant_tap_reduce": []});
            for (k, v) in extra.as_object().unwrap() {
                b[*k] = v.clone();
            }
            b.as_object().unwrap().clone()
        }).clone();
        let flag = |f: &str| json!(in_bz && d.flags.iter().any(|x| x == f));
        let name = json!(d.name);
        let allow: Vec<Value> = (if in_bz { d.allow_x.clone() } else { vec![] }).into_iter().chain(allow.iter().map(|x| json!(x)))
            .chain(self.ce_allow_dicts(cid)).chain(self.kw_lists(cid, "allow").into_iter().map(|x| json!(x))).collect();
        m.put("power", json!(power));
        m.put("cost", json!(d.cost));
        m.put("civs", json!(d.civs));
        m.put("types", json!(self.eff_types(cid)));
        m.put("races", json!(d.races));
        m.put("keywords", json!(kw));
        m.put("names", json!([name]));
        m.put("name", name);
        m.put("allow", Value::Array(allow));
        m.put("deny", Value::Array(deny));
        m.put("breaks", json!(breaks));
        m.put("break_opts", json!(bo));
        m.put("pay_cost", json!(d.cost + self.pay_delta(cid, d.cost)));
        m.put("must_be_blocked", flag("must_be_blocked"));
        m.put("unblockable_vs_creatures", flag("unblockable_vs_creatures"));
        m.put("battle_indestructible", json!(in_bz && d.battle_ind));
        m.put("battle_indestructible_blocking", json!(in_bz && d.battle_ind_blocking));
        m.put("battle_indestructible_filters", json!(if in_bz { d.battle_ind_filters.clone() } else { vec![] }));
        m.put("player_rush", json!(self.player_rush(cid)));
        Value::Object(m)
    }

    fn game_lose(&mut self, loser: i64, reason: &str) {
        if self.s.result.is_none() {
            self.s.result = Some(json!({"winner": 1 - loser, "reason": reason, "turn": self.s.turn}));
        }
    }

    /// バトル（701.13）: plain はパワーだけで勝敗が決まる
    fn battle(&mut self, x: &Value, y: &Value) -> R<()> {
        let (xc, yc) = (x[0].as_i64().unwrap(), y[0].as_i64().unwrap());
        let (px, py) = (self.power(xc) + self.battle_bonus(xc, true, yc), self.power(yc) + self.battle_bonus(yc, false, xc));
        let mut by_power: Vec<&Value> = vec![];
        if px <= py {
            by_power.push(x);
        }
        if py <= px {
            by_power.push(y);
        }
        // 第59弾・第122弾: バトル中（相手が合う時）破壊されないクリーチャーは、負けても破壊されない
        let losers: Vec<&Value> = by_power.iter().copied()
            .filter(|r| !self.battle_indestructible(r[0].as_i64().unwrap(), if *r == x { yc } else { xc })).collect();
        let slay: Vec<Value> = losers
            .iter()
            .filter(|r| self.permits(r[0].as_i64().unwrap(), "slayer"))
            .map(|r| json!([r, if *r == x { y } else { x }]))
            .collect();
        let mut evs: Vec<Value> = losers
            .iter()
            .map(|r| json!({"ev": "move", "subject": r, "to": "graveyard", "reason": "destroy", "battle": true, "opponent": if *r == x { y } else { x }}))
            .collect();
        for r in [x, y] {
            if !by_power.contains(&r) {
                let c = self.s.cards[r[0].as_i64().unwrap() as usize].controller;
                // 第626弾（Python combat.py と同じ）: 勝者が攻撃側かどうかを attacking に載せる
                evs.push(json!({"ev": "battle_win", "subject": r, "opponent": if r == x { y } else { x }, "controller": c, "attacking": r == x}));
            }
        }
        // 「バトルに負けた時」（Python #463）: 破壊の移動より前に拾い、同じ窓の終わりに解決する
        let lose_evs: Vec<Value> = by_power.iter().map(|r| {
            let c = self.s.cards[r[0].as_i64().unwrap() as usize].controller;
            json!({"ev": "battle_lose", "subject": r, "opponent": if *r == x { y } else { x }, "controller": c})
        }).collect();
        let e = self.ev_task(evs);
        let mut inner = vec![];
        if !lose_evs.is_empty() {
            inner.push(self.ev_task(lose_evs));
        }
        inner.push(e);
        let mut ts = self.window(inner);
        if !slay.is_empty() {
            ts.extend(self.window(vec![json!({"t": "slayer", "pairs": slay})]));
        }
        let (cx, cy) = (self.s.cards[xc as usize].controller, self.s.cards[yc as usize].controller);
        ts.push(self.ev_task(vec![
            json!({"ev": "battle_end", "subject": x, "opponent": y, "controller": cx}),
            json!({"ev": "battle_end", "subject": y, "opponent": x, "controller": cy}),
        ]));
        self.push(ts);
        Ok(())
    }

    /// look: true の時の選択肢（Python の _card_option(c, look=True): 山札・シールドでも名前を見せる）
    fn card_option_look(&self, cid: i64) -> Value {
        let c = &self.s.cards[cid as usize];
        json!({"cid": cid, "key": format!("{}:{}:{}", c.zone, c.defn, c.tapped as i32), "name": self.rules.cards[&c.defn].name.clone()})
    }

    fn card_option(&self, cid: i64, key: Option<String>) -> Value {
        let c = &self.s.cards[cid as usize];
        let hidden = c.zone == "shield" || c.zone == "deck";
        let k = key.unwrap_or_else(|| if hidden { c.zone.clone() } else { format!("{}:{}:{}", c.zone, c.defn, c.tapped as i32) });
        json!({"cid": cid, "key": k, "name": if hidden { "?".to_string() } else { self.defs[cid as usize].name.clone() }})
    }

    /// ブレイク（509.3〜509.5）。置換・S・トリガー・S・バックは能力を持つカードだけなので plain では空振り
    fn h_break(&mut self) -> R<Option<Value>> {
        let (victim, by, ph) = {
            let t = self.s.tasks.last().unwrap();
            (t["victim"].as_i64().unwrap(), t["by"].as_i64().unwrap(), t["phase"].as_i64().unwrap())
        };
        if ph == 0 {
            let shields = self.zl("shield", victim).clone();
            let n = (self.s.tasks.last().unwrap()["count"].as_i64().unwrap() as usize).min(shields.len());
            let opts: Vec<Value> = shields.iter().map(|&c| json!({"cid": c, "key": "shield", "name": "?"})).collect();
            // 第663弾: ブレイクされるシールドの選択者（キュロロ型）。被害者のバトルゾーンに
            // break_chooser: victim の常在型があれば被害者が選ぶ
            let mut chooser = by;
            for &src in &self.bz_tops(Some(victim)) {
                let defn = self.s.cards[src as usize].defn.clone();
                if let Some(d) = self.rules.cards.get(&defn) {
                    if d.abil.iter().any(|ab| {
                        ab.get("kind").and_then(|k| k.as_str()) == Some("static")
                            && ab.get("mod").and_then(|m| m.get("break_chooser")).and_then(|v| v.as_str()) == Some("victim")
                    }) {
                        chooser = victim;
                        break;
                    }
                }
            }
            let ans = match self.ask(chooser, "choose_shields", opts, n, n) {
                Ask::Decision(d) => return Ok(Some(d)),
                Ask::Answer(x) => x,
            };
            let chosen: Vec<i64> = ans.iter().map(|&i| shields[i]).collect();
            self.tset("chosen", json!(chosen));
            self.tset("phase", json!(1));
            return Ok(None);
        }
        if ph == 1 {
            let t = self.s.tasks.last().unwrap();
            let fire = t.get("fire_break").and_then(|v| v.as_bool()).unwrap_or(true);
            if fire && t.get("brk_done").is_none() {
                // ブレイクの置換の諮問: 候補なし。印だけ残す
                let chosen = t["chosen"].clone();
                let n = chosen.as_array().unwrap().len();
                let t = self.s.tasks.last_mut().unwrap();
                t["brk_list"] = chosen;
                t["brk_i"] = json!(n);
                t["brk_p"] = json!(0);
                t["brk_cancelled"] = json!([]);
                t["brk_done"] = json!(true);
            }
            let ch: Vec<i64> = self.s.tasks.last().unwrap()["chosen"].as_array().unwrap().iter().map(|v| v.as_i64().unwrap()).collect();
            let victim_p = victim;
            self.tset("st_waiting", json!(true)); // 113.6a: 宣言窓の間は chosen が待機状態（Python の st_waiting と同じ）
            let mut opts: Vec<Value> = vec![];
            for &c in &ch {
                let k = &self.s.cards[c as usize];
                if k.strigger_on || self.s.tasks.last().unwrap().get("strigger").and_then(|v| v.as_str()) == Some("on") {
                    return uns("strigger mark");
                }
                if k.strigger_off || self.s.tasks.last().unwrap().get("strigger").and_then(|v| v.as_str()) == Some("off") {
                    continue;   // S・トリガーの印（使用不可）: 宣言できない（Python の combat と同じ）
                }
                for fi in self.face_list(c) {
                    if self.permits_face(c, "s_trigger", fi) {
                        match fi {
                            None => opts.push(json!({"key": format!("strigger:{}", k.defn), "cid": c})),
                            Some(f) => opts.push(json!({"key": format!("strigger:{}:{}", k.defn, f), "cid": c, "face": f})),
                        }
                    }
                }
            }
            let mut declared: Vec<Value> = vec![];
            if !opts.is_empty() {
                let n = opts.len();
                let ans = match self.ask(victim_p, "declare_strigger", opts.clone(), 0, n) {
                    Ask::Decision(d) => return Ok(Some(d)),
                    Ask::Answer(x) => x,
                };
                let mut seen: Vec<i64> = vec![];
                for i in ans {
                    let cid = opts[i]["cid"].as_i64().unwrap();
                    if !seen.contains(&cid) {
                        seen.push(cid);
                        declared.push(json!([cid, opts[i].get("face").cloned().unwrap_or(Value::Null)]));
                    }
                }
            }
            self.tset("declared", json!(declared));
            self.tset("st_waiting", json!(false));
            self.tset("phase", json!(2));
            return Ok(None);
        }
        // phase 2: S・バックなし → 手札へ
        let tk = self.s.tasks.pop().unwrap();
        let chosen: Vec<i64> = tk["chosen"].as_array().unwrap().iter().map(|v| v.as_i64().unwrap()).filter(|&c| self.s.cards[c as usize].zone == "shield").collect();
        let reason = tk.get("reason").and_then(|v| v.as_str()).unwrap_or("break").to_string();
        let fire0 = tk.get("fire_break").and_then(|v| v.as_bool()).unwrap_or(true);
        let br0 = tk.get("breaker").cloned().unwrap_or(Value::Null);
        let mut seq: Vec<Value> = vec![];
        if fire0 && !br0.is_null() && self.alive(&br0) && !chosen.is_empty() {
            // 「各ブレイクの前に」（第239弾。Python と同じ）: シールド1枚につき1レコード、移動より先に起こす
            seq.push(self.ev_task(chosen.iter().map(|&c| json!({"ev": "break_before", "subject": br0, "player": victim,
                "controller": tk["by"], "shield": self.refv(c)})).collect()));
        }
        let smark = tk.get("strigger").cloned();
        seq.push(self.ev_task(chosen.iter().map(|&c| {
            let mut e = json!({"ev": "move", "subject": self.refv(c), "to": "hand", "reason": reason});
            if let Some(sv) = &smark {
                e["strigger"] = sv.clone();
            }
            e
        }).collect()));
        let mut est = json!({"t": "enqueue_st", "cids": tk["declared"], "player": victim, "strigger": true});
        if !br0.is_null() {
            est["breaker"] = br0.clone();   // Python と同じ（ブレイクしたクリーチャーの帰属。置換の選択で待つ間も digest に載る）
        }
        seq.push(est);
        let fire = tk.get("fire_break").and_then(|v| v.as_bool()).unwrap_or(true);
        if fire && !chosen.is_empty() {
            let mut ev = json!({"ev": "break", "player": victim, "count": chosen.len()});
            let br = tk.get("breaker").cloned().unwrap_or(Value::Null);
            if !br.is_null() && self.alive(&br) {
                ev["subject"] = br.clone();
                let cur = self.s.turn_counters.get("current_attack").cloned().unwrap_or(json!(0));
                self.s.turn_counters.insert(format!("broke_in:{}", br[0].as_i64().unwrap()), cur.clone());
                // 第185弾: その攻撃中にそのクリーチャーがブレイクした枚数（Python 側 h_break と同じキー）
                let k = format!("broke_count:{}:atk{}", br[0].as_i64().unwrap(), cur.as_i64().unwrap_or(0));
                let v = self.s.turn_counters.get(&k).and_then(|v| v.as_i64()).unwrap_or(0) + chosen.len() as i64;
                self.s.turn_counters.insert(k, json!(v));
            }
            seq.push(self.ev_task(vec![ev]));
        }
        if tk.get("in_effect").and_then(|v| v.as_bool()).unwrap_or(false) {
            // S・トリガーの解決中のブレイクは、新しい S・トリガーをその場で解決する（101.4g）
            self.s.seq += 1;
            let w = self.s.seq;
            let mut v = vec![json!({"t": "open_win", "win": w})];
            v.extend(seq);
            v.push(json!({"t": "resolve_pending", "win": w, "only_st": true}));
            v.push(json!({"t": "close_win"}));
            seq = v;
        }
        self.push(seq);
        Ok(None)
    }

    fn st_end(&mut self) -> R<Option<Value>> {
        let sub = self.s.tasks.last().unwrap()["sub"].as_i64().unwrap();
        if sub == 0 {
            self.s.tasks.last_mut().unwrap()["sub"] = json!(1);
            let t = self.ev_task(vec![json!({"ev": "turn_end", "player": self.s.active})]);
            self.push(vec![t]);
            return Ok(None);
        }
        self.expire("end_of_turn")?;   // 511.2
        self.step_done();
        Ok(None)
    }

    // ---- マナの支払いの組（Python 版 _mana_choices と同じ列挙順） ----
    pub fn mana_choices(&self, cid: i64, p: i64, cost: Option<i64>, limit: usize) -> Vec<Vec<i64>> {
        self.mana_choices_f(cid, p, None, cost, limit)
    }
    fn mana_choices_f(&self, cid: i64, p: i64, face: Option<i64>, cost: Option<i64>, limit: usize) -> Vec<Vec<i64>> {
        let d = self.fdef(cid, face);
        let eff = (cost.unwrap_or(d.cost) + self.pay_delta(cid, d.cost)).max(0);   // 継続的な増減（mod cost）
        if eff == 0 && (d.cost == 0 || d.civs.is_empty()) {   // 元からコスト0の札は支払いなし（第292弾）。軽減で0になった札は文明の支払いが要る（112.2b）
            return vec![vec![]];
        }
        let untapped: Vec<i64> = self.zl("mana", p).iter().copied().filter(|&c| !self.s.cards[c as usize].tapped).collect();
        let total_mana: i64 = untapped.iter().map(|&c| self.def(c).mana).sum();
        if (untapped.len() as i64) < d.civs.len() as i64 || total_mana < eff {
            return vec![];
        }
        // 同じ札（定義・裏向き・文明が同じ）を1つの山にまとめる。山はマナゾーンでの初出順（Python 版の pools と同じ。第212弾で並べ替えをやめた）
        struct Pile<'a> {
            defn: &'a str,
            face_down: bool,
            civs: &'a [String],
            mana: i64,
            cids: Vec<i64>,
        }
        let mut piles: Vec<Pile> = vec![];
        for &c in &untapped {
            let k = &self.s.cards[c as usize];
            let civs: &[String] = if k.face_down { &[] } else { &self.def(c).civs };
            // 文明は集合として比べる（並びが違っても同じ山）
            let same = |x: &Pile| x.defn == k.defn && x.face_down == k.face_down
                && x.civs.len() == civs.len() && (x.civs == civs || { let (mut a, mut b) = (x.civs.to_vec(), civs.to_vec()); a.sort(); b.sort(); a == b });
            match piles.iter_mut().find(|x| same(x)) {
                Some(x) => x.cids.push(c),
                None => piles.push(Pile { defn: &k.defn, face_down: k.face_down, civs, mana: self.rules.cards[&k.defn].mana, cids: vec![c] }),
            }
        }
        let need: &[String] = &d.civs;
        let mut out: Vec<Vec<i64>> = vec![];

        /// 選んだ札で必要な文明を1枚ずつ賄えるか
        fn civ_ok(piles: &[Pile], cnt: &[i64], need: &[String]) -> bool {
            if need.is_empty() {
                return true;
            }
            fn rec(j: usize, need: &[String], piles: &[Pile], left: &mut [i64]) -> bool {
                if j == need.len() {
                    return true;
                }
                for i in 0..piles.len() {
                    if left[i] > 0 && piles[i].civs.contains(&need[j]) {
                        left[i] -= 1;
                        if rec(j + 1, need, piles, left) {
                            return true;
                        }
                        left[i] += 1;
                    }
                }
                false
            }
            rec(0, need, piles, &mut cnt.to_vec())
        }
        fn take(piles: &[Pile], cnt: &[i64]) -> Vec<i64> {
            piles.iter().zip(cnt).flat_map(|(x, &k)| x.cids.iter().take(k as usize).copied()).collect()
        }

        #[allow(clippy::too_many_arguments)]
        fn dfs(i: usize, cnt: &mut Vec<i64>, total: i64, zeros: i64, eff: i64, piles: &[Pile], need: &[String], limit: usize, out: &mut Vec<Vec<i64>>) {
            if out.len() >= limit {
                return;
            }
            if i == piles.len() {
                if total == eff && civ_ok(piles, cnt, need) {
                    out.push(take(piles, cnt));
                }
                return;
            }
            let m = piles[i].mana;
            let bound = if m != 0 { (eff - total).div_euclid(m) } else { need.len() as i64 - zeros };
            let mut k = (piles[i].cids.len() as i64).min(bound);
            while k >= 0 {
                cnt.push(k);
                dfs(i + 1, cnt, total + k * m, zeros + if m == 0 { k } else { 0 }, eff, piles, need, limit, out);
                cnt.pop();
                k -= 1;
            }
        }

        fn floor_dfs(i: usize, cnt: &mut Vec<i64>, left: i64, piles: &[Pile], need: &[String], limit: usize, out: &mut Vec<Vec<i64>>) {
            if out.len() >= limit {
                return;
            }
            if i == piles.len() {
                if left == 0 && civ_ok(piles, cnt, need) {
                    out.push(take(piles, cnt));
                }
                return;
            }
            let mut k = (piles[i].cids.len() as i64).min(left);
            while k >= 0 {
                cnt.push(k);
                floor_dfs(i + 1, cnt, left - k, piles, need, limit, out);
                cnt.pop();
                k -= 1;
            }
        }

        let mut cnt = vec![];
        if (eff as usize) < need.len() {
            floor_dfs(0, &mut cnt, need.len() as i64, &piles, need, limit, &mut out);
        } else {
            dfs(0, &mut cnt, 0, 0, eff, &piles, need, limit, &mut out);
        }
        out
    }

    // ---- イベント ----
    fn h_event(&mut self) -> R<Option<Value>> {
        // 置換効果の決定（609.9a）: まずターン・プレイヤーが束の全イベントについて決め、次に非ターン・プレイヤー。決め終えたら同時に適用する。
        // G・リンクの離脱置換は plain では起きない
        let order = [self.s.active, 1 - self.s.active];
        {
            // Python の G・リンク離脱の走査が残す印（対局が途中で終わると digest に出る）
            let t = self.s.tasks.last_mut().unwrap();
            let n = t["evs"].as_array().unwrap().len();
            if t.get("link_chosen").is_none() {
                t["link_chosen"] = json!([]);
            }
            if n > 0 {
                t["link_i"] = json!(n);
            }
        }
        loop {
            let (rp, i, n) = {
                let t = self.s.tasks.last().unwrap();
                (t["rp"].as_i64().unwrap(), t["i"].as_i64().unwrap() as usize, t["evs"].as_array().unwrap().len())
            };
            if rp >= 2 {
                break;
            }
            if i >= n {
                let t = self.s.tasks.last_mut().unwrap();
                t["i"] = json!(0);
                t["rp"] = json!(rp + 1);
                continue;
            }
            let (ev, skipped) = {
                let t = self.s.tasks.last().unwrap();
                (t["evs"][i].clone(), t["skip"].as_array().unwrap().contains(&json!(i)))
            };
            if !ev.get("replaced").and_then(|v| v.as_bool()).unwrap_or(false) && !skipped {
                match self.replacement(&ev, order[rp as usize])? {
                    Ok(Some(child)) => {
                        let t = self.s.tasks.last_mut().unwrap();
                        t["skip"].as_array_mut().unwrap().push(json!(i));
                        t["instead"].as_array_mut().unwrap().push(child);
                    }
                    Ok(None) => {}
                    Err(d) => return Ok(Some(d)),
                }
            }
            self.s.tasks.last_mut().unwrap()["i"] = json!(i + 1);
        }
        let (has_instead, applying) = {
            let t = self.s.tasks.last().unwrap();
            (!t["instead"].as_array().unwrap().is_empty(), t["applying"].as_bool().unwrap_or(false))
        };
        if has_instead && !applying {
            // 置換後のイベントを集めてから、束と同時に適用する（609.9）
            let t = self.s.tasks.last_mut().unwrap();
            t["applying"] = json!(true);
            let inst = t["instead"].as_array().unwrap().clone();
            self.push(inst);
            return Ok(None);
        }
        let t = self.s.tasks.pop().unwrap();
        let skip = t["skip"].as_array().unwrap().clone();
        let mut evs: Vec<Value> = t["evs"].as_array().unwrap().iter().enumerate()
            .filter(|(k, _)| !skip.contains(&json!(*k))).map(|(_, e)| e.clone()).collect();
        evs.extend(t["captured"].as_array().unwrap().iter().cloned());
        self.apply_batch(evs)?;
        Ok(None)
    }

    /// 適用前のイベントを、置換の照合用レコードにする（Python 版 _record_for の move の部分）
    fn record_for(&self, ev: &Value) -> Option<Value> {
        if ev["ev"] == "draw" {
            let mut rec = json!({"ev": "draw", "player": ev["player"]});
            if ev.get("turn_draw").and_then(|v| v.as_bool()).unwrap_or(false) {
                rec["turn_draw"] = json!(true);
            }
            return Some(rec);
        }
        if ev["ev"] != "move" || !self.alive(&ev["subject"]) {
            return None;
        }
        let cid = ev["subject"][0].as_i64().unwrap();
        let c = &self.s.cards[cid as usize];
        let from = if c.zone == "hold" { ev.get("from").cloned().unwrap_or(Value::Null) } else { json!(c.zone) };
        let mut rec = json!({"ev": "move", "subject": ev["subject"], "from": from, "to": ev["to"], "reason": ev["reason"], "controller": c.controller,
            "position": ev.get("position").cloned().unwrap_or_else(|| json!("top"))});   // 第290弾（Python と同じ）: 常に載る
        for k in ["cause", "cause_defn"] {
            if ev.get(k).map_or(false, |v| v.as_str().map_or(false, |x| !x.is_empty())) {
                rec[k] = ev[k].clone();
            }
        }
        if ev.get("cause_defn").map_or(false, |v| v.as_str().map_or(false, |x| !x.is_empty())) {
            rec["cause_kind"] = ev["cause_kind"].clone();
        }
        if let Some(b) = ev.get("by") {
            rec["by"] = b.clone();
        }
        if ev.get("stack_on").map_or(false, |v| !v.is_null()) {
            rec["stacked"] = json!(true);
        }
        if let Some(v) = ev.get("via").filter(|v| v.as_str().map_or(false, |x| !x.is_empty())) {
            rec["via"] = v.clone();   // 出し方の印（ジェネレート）。Python の _record_for と同じ
        }
        if ev.get("battle").and_then(|v| v.as_bool()).unwrap_or(false) {
            rec["battle"] = json!(true);   // 第332弾（Python と同じ）
        }
        if ev.get("opponent").map_or(false, |v| !v.is_null()) {
            rec["opponent"] = ev["opponent"].clone();   // 第639弾（Python と同じ）
        }
        if ev.get("no_trigger").and_then(|v| v.as_bool()).unwrap_or(false) {
            rec["no_trigger"] = json!(true);
        }
        if ev.get("alt").and_then(|v| v.as_bool()).unwrap_or(false) {
            rec["alt"] = json!(true);
        }
        if ev.get("vivid").and_then(|v| v.as_bool()).unwrap_or(false) {
            rec["vivid"] = json!(true);
        }
        if ev.get("unpaid").and_then(|v| v.as_bool()).unwrap_or(false) {
            rec["unpaid"] = json!(true);
        } else if ev["to"] == "bz" && ev["reason"].as_str() != Some("summon") && rec["from"].as_str() != Some("bz") {
            rec["unpaid"] = json!(true);   // 第257弾（Python と同じ）
        }
        if !c.under.is_empty()
            && ((rec["from"].as_str() == Some("bz") && ev["to"].as_str() != Some("bz"))
                || (rec["from"].as_str() == Some("shield") && !["bz", "shield"].contains(&ev["to"].as_str().unwrap_or(""))))
            && !ev.get("card_only").and_then(|v| v.as_bool()).unwrap_or(false) {
            // 一緒に離れる下のカードすべて（第294弾。Python と同じ。plain では star 進化は無い）
            rec["was_under"] = Value::Array(c.under.iter().map(|&u| self.refv(u)).collect());
        }
        if c.zone == "bz" && c.top_of >= 0 && c.seal_of < 0 {
            // 下にあったカードが単独で動く: 宿主の移動直前の姿を載せる（from_under 照合用）
            let h = c.top_of;
            let hc = &self.s.cards[h as usize];
            rec["host"] = self.refv(h);
            rec["host_lki"] = json!({"defn": hc.defn, "face": hc.face, "controller": hc.controller, "zone": "bz", "tapped": hc.tapped,
                "chars": self.chars_json(h), "ref": self.refv(h)});
        }
        Some(rec)
    }

    /// プレイヤー p の置換効果の選択（Python 版 _replacement）。Ok(None): 置換なし / Ok(Some(task)): 置換後に実行する効果 / Err: 決定待ち
    fn replacement(&mut self, ev: &Value, p: i64) -> R<Result<Option<Value>, Value>> {
        let mut srcs = self.bz_tops(Some(p));
        if let Some(subj) = ev.get("subject").filter(|v| !v.is_null()) {
            if self.alive(subj) {
                let sc = subj[0].as_i64().unwrap();
                if self.s.cards[sc as usize].controller == p && !srcs.contains(&sc) {
                    srcs.push(sc);
                }
            }
        }
        for &x in self.zl("shield", p) {
            if !srcs.contains(&x) {
                srcs.push(x);
            }
        }
        srcs.retain(|&c| self.def(c).has_replace());
        if srcs.is_empty() {
            return Ok(Ok(None));   // 置換型の能力を持つ札が無い
        }
        let rec = match self.record_for(ev) {
            Some(r) => r,
            None => return Ok(Ok(None)),
        };
        let mut cands: Vec<(i64, usize, Value)> = vec![];
        for src in srcs {
            let zone = self.s.cards[src as usize].zone.clone();
            let ctrl = self.s.cards[src as usize].controller;
            for (i, ab) in self.def(src).abil.iter().enumerate() {
                if ab["kind"] != "replace" {
                    continue;
                }
                if zone != "bz" && ab.get("zone").and_then(|v| v.as_str()) != Some(zone.as_str()) {
                    continue;
                }
                if !self.when_match(&ab["when"], &rec, src, ctrl) {
                    continue;
                }
                if let Some(cond) = ab.get("if") {
                    let env = json!({"you": ctrl, "self": self.refv(src), "event": rec, "vars": {}});
                    if !self.eval_cond(cond, &env)? {
                        continue;
                    }
                }
                cands.push((src, i, ab.clone()));
            }
        }
        if cands.is_empty() {
            return Ok(Ok(None));
        }
        let mut opts: Vec<Value> = cands.iter()
            .map(|(s_, i, _)| json!({"key": format!("replace:{}:{}", self.s.cards[*s_ as usize].defn, i), "cid": s_, "ab": i})).collect();
        if cands.iter().all(|(_, _, ab)| ab.get("optional").and_then(|v| v.as_bool()).unwrap_or(false)) {
            opts.push(json!({"key": "decline"}));   // 任意の置換: 見送れる（Python の _replacement と同じ）
        }
        let ans = match self.ask(p, "choose_replacement", opts.clone(), 1, 1) {
            Ask::Decision(d) => return Ok(Err(d)),
            Ask::Answer(x) => x,
        };
        if ans[0] >= cands.len() {
            return Ok(Ok(None));
        }
        let (src, _, ab) = &cands[ans[0]];
        let env = json!({"you": self.s.cards[*src as usize].controller, "self": self.refv(*src), "event": rec,
            "vars": {}, "no_replace": true, "capture": true});
        Ok(Ok(Some(json!({"t": "effect", "ops": ab["instead"], "pc": 0, "env": env, "os": {}}))))
    }

    fn apply_batch(&mut self, evs: Vec<Value>) -> R<()> {
        if !evs.is_empty() && !evs.iter().any(|e| e.get("sba").and_then(|v| v.as_bool()).unwrap_or(false)) {
            self.s.sba_held.clear();
        }
        let mut records: Vec<Value> = vec![];
        for ev in &evs {
            records.extend(self.apply_one(ev)?);
        }
        for r in &records {
            if r["ev"] == "break" {
                let k = format!("broken:{}", r["player"].as_i64().unwrap());
                let n = self.s.turn_counters.get(&k).and_then(|v| v.as_i64()).unwrap_or(0) + r.get("count").and_then(|v| v.as_i64()).unwrap_or(0);
                self.s.turn_counters.insert(k, json!(n));
            }
        }
        self.record_history(&mut records);
        self.sba()?;
        for r in records.iter_mut() {
            self.collect_triggers(r);
        }
        Ok(())
    }

    /// 移動元つきの履歴カウンタ（Python 版 _hist_bump_from。hist:<kind>_from_<zone>:<player>）
    fn hist_bump_from(&mut self, kind: &str, frm: &str, player: i64) {
        if !frm.is_empty() {
            self.hist_bump(&format!("{}_from_{}", kind, frm), player, 1);
        }
    }
    fn hist_bump(&mut self, kind: &str, player: i64, n: i64) -> i64 {
        let k = format!("hist:{}:{}", kind, player);
        let v = self.s.turn_counters.get(&k).and_then(|v| v.as_i64()).unwrap_or(0) + n;
        self.s.turn_counters.insert(k, json!(v));
        v
    }

    fn push_list(&mut self, k: String, v: i64) {
        let mut l = self.s.turn_counters.get(&k).and_then(|v| v.as_array().cloned()).unwrap_or_default();
        l.push(json!(v));
        self.s.turn_counters.insert(k, Value::Array(l));
    }

    /// 履歴カウンタ（Python 版 _record_history。ここで扱うのは plain の対戦で起きる種類だけ）
    fn record_history(&mut self, records: &mut [Value]) {
        for rec in records.iter_mut() {
            match rec["ev"].as_str().unwrap_or("") {
                "move" => {
                    let ctrl = if rec["lki"].is_null() { rec["controller"].as_i64().unwrap() } else { rec["lki"]["controller"].as_i64().unwrap() };
                    let rc = rec["controller"].as_i64().unwrap();
                    let (frm, to) = (rec["from"].as_str().unwrap_or("").to_string(), rec["to"].as_str().unwrap_or("").to_string());
                    let (frm, to) = (frm.as_str(), to.as_str());
                    if to == "shield" {
                        self.hist_bump("shield_put", rc, 1);
                        self.hist_bump_from("shield_put", frm, rc);
                    }
                    let has_host = rec.get("host").map_or(false, |v| !v.is_null());
                    if frm == "shield" && to != "shield" && !has_host {
                        self.hist_bump("shield_left", ctrl, 1);
                    }
                    if frm == "shield" && to == "hand" && !has_host {
                        self.hist_bump("shield_to_hand", ctrl, 1);   // 第775弾（Python events.py と同じ）
                    }
                    if frm == "shield" && to == "graveyard" && !has_host {
                        // 第512弾（Python と同じ）: 「このターン、シールドから墓地に置かれた」条件用に cid リストも残す
                        self.push_list(format!("shield_grave:{}", ctrl), rec["subject"][0].as_i64().unwrap());
                    }
                    if to == "mana" {
                        let n = self.hist_bump("mana_put", rc, 1);
                        self.hist_bump_from("mana_put", frm, rc);
                        rec["ord"] = json!({"mana_put": n});
                    }
                    if to == "bz" {
                        let n = self.hist_bump("enter", rc, 1);
                        self.hist_bump_from("enter", frm, rc);
                        rec["ord"] = json!({"enter": n});
                        if rec.get("unpaid").and_then(|v| v.as_bool()).unwrap_or(false) {
                            self.hist_bump("enter_unpaid", rc, 1);
                            // 第348弾（Python と同じ）: 種類で絞れるよう cid リストも残す
                            self.push_list(format!("enter_unpaid:{}", rc), rec["subject"][0].as_i64().unwrap());
                        }
                        if rec.get("via").and_then(|v| v.as_str()) == Some("generate") {
                            // 実行したタマシード等は「使った」履歴（Python と同じ）
                            let c = rec["subject"][0].as_i64().unwrap();
                            let d = self.def(c);
                            let snap = json!({"cost": d.cost, "types": d.types, "civs": d.civs});
                            let k = format!("hist:used:{}", rc);
                            let e = self.s.turn_counters.entry_or(&k, json!([]));
                            e.as_array_mut().unwrap().push(snap);
                        }
                    }
                    if frm == "bz" && to != "bz" {
                        if !has_host {   // 下にあったカードはクリーチャーとして離れた数に入れない
                            self.hist_bump("leave", ctrl, 1);
                            if to == "graveyard" && rec["reason"] == "destroy" {
                                self.hist_bump("destroyed", ctrl, 1);
                                // 第764弾（Python と同じ）: 破壊された cid リストも残す（filter destroyed_this_turn 用）
                                self.push_list(format!("destroyed:{}", ctrl), rec["subject"][0].as_i64().unwrap());
                            }
                        }
                        if to == "graveyard" || to == "mana" {
                            // 第764弾（Python と同じ）: バトルゾーンを離れた cid リスト（filter left_bz_this_turn 用。下のカードも数える）
                            self.push_list(format!("left_bz:{}", ctrl), rec["subject"][0].as_i64().unwrap());
                        }
                    }
                    if to == "graveyard" {
                        // 第764弾（Python と同じ）: 墓地に置かれた枚数＋cid リスト（turn_count kind: graveyard_put 用）
                        self.hist_bump("graveyard_put", ctrl, 1);
                        self.push_list(format!("grave_put:{}", ctrl), rec["subject"][0].as_i64().unwrap());
                    }
                    if to == "graveyard" && rec["reason"] == "discard" {
                        self.hist_bump("discard", ctrl, 1);
                        self.hist_bump_from("discard", frm, ctrl);
                    }
                }
                "summon" => {
                    let n = self.hist_bump("summon", rec["controller"].as_i64().unwrap(), 1);
                    rec["ord"] = json!({"summon": n});
                    if !rec["subject"].is_null() {
                        // 第518弾（Python と同じ）: 種類で絞れるよう cid リストも残す
                        self.push_list(format!("summoned:{}", rec["controller"].as_i64().unwrap()), rec["subject"][0].as_i64().unwrap());
                    }
                }
                "draw" => {
                    let n = self.hist_bump("draw", rec["player"].as_i64().unwrap(), 1);
                    rec["ord"] = json!({"draw": n});
                }
                "break" => {
                    let cnt = rec.get("count").and_then(|v| v.as_i64()).unwrap_or(1);
                    self.hist_bump("broken", rec["player"].as_i64().unwrap(), cnt);
                    if let Some(s) = rec.get("subject") {
                        if !s.is_null() {
                            let k = format!("hist:broke_by:{}", s[0].as_i64().unwrap());
                            let v = self.s.turn_counters.get(&k).and_then(|v| v.as_i64()).unwrap_or(0) + cnt;
                            self.s.turn_counters.insert(k, json!(v));
                        }
                    }
                }
                "attack" => {
                    let a = rec["controller"].as_i64().unwrap();
                    let att = rec["subject"][0].as_i64().unwrap();
                    let n = self.hist_bump("attack", a, 1);
                    self.push_list(format!("hist:attackers:{}", a), att);
                    let k = format!("hist:attack_by:{}", att);
                    let v = self.s.turn_counters.get(&k).and_then(|v| v.as_i64()).unwrap_or(0) + 1;
                    self.s.turn_counters.insert(k, json!(v));
                    rec["ord"] = json!({"attack": n, "attack_by": v});
                    if let Some(tg) = rec["target"].as_array() {
                        let k2 = format!("hist:attack_on:{}", tg[0].as_i64().unwrap());
                        let v = self.s.turn_counters.get(&k2).and_then(|v| v.as_i64()).unwrap_or(0) + 1;
                        self.s.turn_counters.insert(k2, json!(v));
                    }
                }
                "cast" => {
                    let p = rec["player"].as_i64().unwrap();
                    let n = self.hist_bump("cast", p, 1);
                    rec["ord"] = json!({"cast": n});
                    if let Some(c) = rec["subject"][0].as_i64() {
                        let d = self.def(c);
                        let snap = json!({"cost": d.cost, "types": d.types, "civs": d.civs});
                        let k = format!("hist:used:{}", p);
                        let e = self.s.turn_counters.entry_or(&k, json!([]));
                        e.as_array_mut().unwrap().push(snap);
                    }
                    if rec.get("unpaid").and_then(|v| v.as_bool()) == Some(true) {   // 第835弾: マナをタップせずに唱えた呪文の履歴
                        self.hist_bump("cast_unpaid", p, 1);
                        if let Some(c) = rec["subject"][0].as_i64() {
                            let e = self.s.turn_counters.entry_or(&format!("cast_unpaid:{}", p), json!([]));
                            e.as_array_mut().unwrap().push(json!(c));
                        }
                    }
                }
                "block" => { self.hist_bump("block", rec["controller"].as_i64().unwrap(), 1); }
                "battle_win" => { self.hist_bump("battle_win", rec["controller"].as_i64().unwrap(), 1); }   // 第382弾: Python 版 _record_history の battle_win 集約のミラー
                "tap" => {
                    // 第575弾: Python 版 _record_history の tap 集約のミラー（attack_by と同じ方式のクリーチャー単位の数え＋ord 刻印）
                    let p = rec["controller"].as_i64().unwrap();
                    self.hist_bump("tap", p, 1);
                    let tp = rec["subject"][0].as_i64().unwrap();
                    let k = format!("hist:tap_by:{}", tp);
                    let v = self.s.turn_counters.get(&k).and_then(|v| v.as_i64()).unwrap_or(0) + 1;
                    self.s.turn_counters.insert(k, json!(v));
                    rec["ord"] = json!({"tap_by": v});
                }
                "untap" => {
                    // 状態が実際に変わったアンタップだけ。場のクリーチャーは untap_creature も数える（マナのアンタップを除く）
                    let p = rec["controller"].as_i64().unwrap();
                    self.hist_bump("untap", p, 1);
                    let uc = rec["subject"][0].as_i64().unwrap();
                    if self.alive(&rec["subject"]) && self.s.cards[uc as usize].zone == "bz" && self.is_creature_now(uc) {
                        self.hist_bump("untap_creature", p, 1);
                    }
                }
                _ => {}
            }
        }
    }

    /// 適用して、生まれたレコードを返す
    fn apply_one(&mut self, ev: &Value) -> R<Vec<Value>> {
        let kind = ev["ev"].as_str().unwrap_or("");
        match kind {
            "draw" => {
                let p = ev["player"].as_i64().unwrap();
                let deck = &self.s.zones["deck"][p as usize];
                if deck.is_empty() {
                    return Ok(vec![]);
                }
                let cid = deck[0];
                self.raw_move(cid, "hand", "top", None);
                self.s.cards[cid as usize].drawn_turn = self.s.turn;
                let k = format!("drew:{}", p);
                let n = self.s.turn_counters.get(&k).and_then(|v| v.as_i64()).unwrap_or(0) + 1;
                self.s.turn_counters.insert(k, json!(n));
                let r = self.refv(cid);
                let mut drec = json!({"ev": "draw", "player": p, "subject": r});
                if ev.get("turn_draw").and_then(|v| v.as_bool()).unwrap_or(false) {
                    drec["turn_draw"] = json!(true);
                }
                Ok(vec![
                    drec,
                    json!({"ev": "move", "subject": r, "lki": null, "from": "deck", "to": "hand", "reason": "draw", "controller": p}),
                ])
            }
            "tap" | "untap" => {
                if !self.alive(&ev["subject"]) {
                    return Ok(vec![]);
                }
                let cid = ev["subject"][0].as_i64().unwrap();
                let c = &mut self.s.cards[cid as usize];
                if c.tapped == (kind == "tap") {
                    return Ok(vec![]);
                }
                c.tapped = kind == "tap";
                let mut rec = json!({"ev": kind, "subject": ev["subject"], "controller": c.controller});
                for k in ["via", "by", "cause", "cause_defn", "cause_kind"] {
                    if let Some(v) = ev.get(k) {
                        if !v.is_null() && !(k == "via" && v == false) {
                            rec[k] = v.clone();
                        }
                    }
                }
                Ok(vec![rec])
            }
            "move" => {
                if !self.alive(&ev["subject"]) {
                    return Ok(vec![]);
                }
                let cid = ev["subject"][0].as_i64().unwrap();
                let to = ev["to"].as_str().unwrap_or("");
                let czone = self.s.cards[cid as usize].zone.clone();
                let from = if czone == "hold" { ev["from"].as_str().unwrap_or("").to_string() } else { czone.clone() };
                let reason = ev.get("reason").and_then(|v| v.as_str()).unwrap_or("");
                let ctl_before = self.s.cards[cid as usize].controller;
                let (tapped_before, gen_before, face_before) = {
                    let c = &self.s.cards[cid as usize];
                    (c.tapped, c.gen, c.face)
                };
                let chars_before = self.chars_json(cid);
                let was_face_up = self.s.cards[cid as usize].face_up;   // 移動前の表向き（シールドを表向きで離れた時のレコード用。Python と同じ）
                let defn_before = self.s.cards[cid as usize].defn.clone();
                let exlife_before = self.s.cards[cid as usize].exlife_of.clone();
                let generate_hold = to == "bz" && czone == "hold" && reason == "put" && ev.get("via").and_then(|v| v.as_str()) == Some("generate");   // タマシードのジェネレート
                let summon_hold = to == "bz" && czone == "hold" && (reason == "summon" || generate_hold);
                let resolve_hold = czone == "hold" && ((to == "graveyard" || to == "mana" || to == "shield") && reason == "resolve" || to == "shield" && reason == "put");   // 唱え終えた呪文（スローリー・チェーンは自身をシールドへ）
                if czone == "hold" && !summon_hold && !resolve_hold {
                    return uns(format!("move {}→{} {} {}", from, to, reason, self.s.cards[cid as usize].defn));
                }
                if to == "bz" && czone != "hold" && !self.permits(cid, "enter_bz") {
                    return Ok(vec![]);   // 出せない（効果で出す場合はここで止まる）
                }
                let ctl = if summon_hold { Some(ev["controller"].as_i64().unwrap()) } else { None };
                let pos = ev.get("position").and_then(|v| v.as_str()).unwrap_or("top").to_string();
                // このカード自身が他のカードの下にあった場合の宿主（移動直前の姿。from_under 照合用）
                let host = {
                    let c = &self.s.cards[cid as usize];
                    if from == "bz" && c.top_of >= 0 && c.seal_of < 0 {
                        let h = c.top_of;
                        let hc = &self.s.cards[h as usize];
                        Some((self.refv(h), json!({"defn": hc.defn, "face": hc.face, "controller": hc.controller, "zone": "bz",
                            "tapped": hc.tapped, "chars": self.chars_json(h), "ref": self.refv(h)})))
                    } else { None }
                };
                let unders: Vec<i64> = self.s.cards[cid as usize].under.clone();
                let under_lkis: Vec<(i64, Value)> = if from == "bz" && to != "bz" {
                    unders.iter().map(|&u| {
                        let uc = &self.s.cards[u as usize];
                        (u, json!({"defn": uc.defn, "face": uc.face, "controller": uc.controller, "zone": from, "tapped": uc.tapped,
                            "chars": self.chars_json(u), "ref": self.refv(u), "face_up": uc.face_up}))
                    }).collect()
                } else { vec![] };
                self.raw_move(cid, to, &pos, ctl);
                let face_up_put = ev.get("face_up").and_then(|v| v.as_bool()).unwrap_or(false) && to == "shield";
                if face_up_put {
                    // 「表向きでシールドゾーンに置く」（シールド・ゴー等）。下のカードを動かす前（Python と同じ順）: 表向きにして公開の記録を残す（Python の note_public と同じ欄）
                    self.s.cards[cid as usize].face_up = true;
                    let c = &self.s.cards[cid as usize];
                    let idx = self.s.zones["shield"][c.owner as usize].iter().position(|&x| x == cid).map_or(-1, |i| i as i64);
                    let rec = json!({"n": self.s.pub_len(), "turn": self.s.turn, "kind": "face_up", "viewers": [0, 1], "cid": cid, "gen": c.gen,
                        "defn": c.defn, "owner": c.owner, "zone": "shield", "idx": idx});
                    self.s.r#pub.push(rec);
                }
                for &u in &unders {   // クリーチャーとして離れたら下のカードも同じゾーンへ（109.2b）
                    if self.s.cards[u as usize].zone == "bz" || self.s.cards[u as usize].top_of == cid {
                        self.raw_move(u, to, "top", None);
                    }
                }
                // 進化: 進化元（超無限墓地進化は墓地から）を重ねる
                let mut evo_bases: Vec<i64> = vec![];
                if let Some(so) = ev.get("stack_on").filter(|v| !v.is_null()) {
                    if to == "bz" && self.alive(so) {
                        let base = so[0].as_i64().unwrap();
                        if self.s.cards[base as usize].zone != "bz" {
                            self.raw_move(base, "bz", "top", None);
                        }
                        self.stack(cid, base, false);
                        if ev.get("evolution").is_some() {
                            evo_bases.push(base);
                        }
                        for x in ev.get("stack_more").and_then(|v| v.as_array()).cloned().unwrap_or_default() {
                            if !self.alive(&x) {
                                continue;
                            }
                            let xc = x[0].as_i64().unwrap();
                            if self.s.cards[xc as usize].zone == "graveyard" {
                                self.raw_move(xc, "bz", "top", None);
                            }
                            if self.s.cards[xc as usize].zone == "bz" {
                                self.stack(cid, xc, true);
                                if ev.get("evolution").is_some() {
                                    evo_bases.push(xc);
                                }
                            }
                        }
                    }
                }
                if ev.get("tapped").and_then(|v| v.as_bool()).unwrap_or(false) {
                    self.s.cards[cid as usize].tapped = true;   // 「タップして置く」
                }
                if from == "shield" && was_face_up && !unders.is_empty() {
                    return uns("face_up shield with unders");   // 裁きの紋章（Python だけ）
                }
                if ev.get("sst").and_then(|v| v.as_bool()).unwrap_or(false) {
                    self.s.cards[cid as usize].sst = true;
                }
                if ev.get("stp").and_then(|v| v.as_bool()).unwrap_or(false) {
                    self.s.cards[cid as usize].stp = true;
                }
                if let Some(st) = ev.get("summon_tapped").and_then(|v| v.as_array()) {
                    if !st.is_empty() {
                        self.s.cards[cid as usize].summon_tapped = st.iter()
                            .map(|e| json!({"ref": e["ref"].clone(), "races": e.get("races").cloned().unwrap_or(json!([]))})).collect();
                    }
                }
                let after = self.s.cards[cid as usize].controller;
                let mut out = vec![json!({"ev": "move", "subject": self.refv(cid), "lki": {"defn": defn_before, "face": face_before, "controller": ctl_before, "zone": from, "tapped": tapped_before,
                        "chars": chars_before, "ref": [cid, gen_before], "exlife_of": exlife_before}, "from": from, "to": to,
                    "reason": reason, "controller": after})];
                if ev.get("unpaid").and_then(|v| v.as_bool()).unwrap_or(false) {
                    out[0]["unpaid"] = json!(true);
                } else if to == "bz" && reason != "summon" && from != "bz" {
                    out[0]["unpaid"] = json!(true);   // 第257弾（Python と同じ）: 効果で出されたカードは支払わずに出ている
                }
                if let Some(pv) = ev.get("position") {
                    out[0]["position"] = pv.clone();   // 第290弾（Python と同じ）: 置かれた位置
                }
                if ev.get("battle").and_then(|v| v.as_bool()).unwrap_or(false) {
                    out[0]["battle"] = json!(true);   // 第332弾（Python と同じ）: バトルで負けて破壊された
                }
                if ev.get("opponent").map_or(false, |v| !v.is_null()) {
                    out[0]["opponent"] = ev["opponent"].clone();   // 第639弾（Python と同じ）
                }
                if ev.get("alt").and_then(|v| v.as_bool()).unwrap_or(false) {
                    out[0]["alt"] = json!(true);   // Python と同じ
                }
                if ev.get("vivid").and_then(|v| v.as_bool()).unwrap_or(false) {
                    out[0]["vivid"] = json!(true);   // Python と同じ
                }
                if ev.get("no_trigger").and_then(|v| v.as_bool()).unwrap_or(false) {
                    out[0]["no_trigger"] = json!(true);   // 第213弾（Python と同じ）
                }
                if ev.get("face_up").and_then(|v| v.as_bool()).unwrap_or(false) || (from == "shield" && was_face_up) {
                    out[0]["face_up"] = json!(true);   // 表向きで置かれた／表向きのシールドが離れた（Python と同じ）
                }
                if to == "hand" {
                    // S・トリガーの印（バンドC2 U68、Python と同じ）: 手札に加わったカード（束の下のカードも含む）に印を付ける
                    match ev.get("strigger").and_then(|v| v.as_str()) {
                        Some("off") => {
                            let mut us = vec![cid];
                            us.extend(unders.iter().copied().filter(|&u| self.s.cards[u as usize].zone == "hand"));
                            for u in us {
                                self.s.cards[u as usize].strigger_off = true;
                            }
                        }
                        Some(_) => return uns("strigger on"),
                        None => {}
                    }
                }
                {
                    // 第294弾（Python と同じ）: 一緒に離れた下のカードすべて（移動後の姿）
                    let wu: Vec<Value> = unders.iter().filter(|&&u| self.s.cards[u as usize].zone == to)
                        .map(|&u| self.refv(u)).collect();
                    if !wu.is_empty() {
                        out[0]["was_under"] = Value::Array(wu);
                    }
                }
                if ev.get("stack_on").map_or(false, |v| !v.is_null()) {
                    out[0]["stacked"] = json!(true);
                }
                if let Some(v) = ev.get("via").filter(|v| v.as_str().map_or(false, |x| !x.is_empty())) {
                    out[0]["via"] = v.clone();
                }
                for k in ["cause", "cause_defn", "cause_kind"] {
                    if let Some(v) = ev.get(k) {
                        if v.as_str().map_or(false, |x| !x.is_empty()) {
                            out[0][k] = v.clone();
                        }
                    }
                }
                if let Some(b) = ev.get("by") {
                    if !b.is_null() {
                        out[0]["by"] = b.clone();
                    }
                }
                if to == "bz" {
                    if self.is_creature_now(cid) {
                        self.push_list(format!("entered:{}", after), cid);   // 「このターンに出たクリーチャー」（タマシードは数えない）
                    }
                    if self.def(cid).races.iter().any(|r| r.contains("コマンド")) {
                        // コマンドが出た時、同じ文明の自身のカードから封印を1つ墓地に置く
                        // （第673弾: seal_release 許可で禁断の封印外し禁止を表す。禁断が出ている間はタスクを積まない）
                        if self.permits(cid, "seal_release") {
                            let civs = self.def(cid).civs.clone();
                            self.s.tasks.push(json!({"t": "seal_release", "player": after, "civs": civs}));
                        }
                    }
                }
                if to == "bz" && self.def(cid).keywords.iter().any(|k| k == "ex_life") {
                    // EXライフ: 山札の上から1枚をシールド化してこのクリーチャーに紐付ける（Python _exlife_shield と同じ）
                    let top = self.zl("deck", after).first().copied();
                    if let Some(top) = top {
                        self.raw_move(top, "shield", "top", None);
                        let r = self.refv(cid);
                        self.s.cards[top as usize].exlife_of = Some(r);
                        out.push(json!({"ev": "move", "subject": self.refv(top), "lki": null, "from": "deck", "to": "shield",
                            "reason": "put", "controller": after}));
                    }
                }
                if reason == "summon" {
                    out.push(json!({"ev": "summon", "subject": self.refv(cid), "controller": after, "player": after,
                        "unpaid": ev.get("unpaid").and_then(|v| v.as_bool()).unwrap_or(false)}));
                }
                for b in evo_bases {   // 「進化元になる時」: 進化元を subject、出たクリーチャーを top とする合成レコード
                    out.push(json!({"ev": "evolve_base", "subject": self.refv(b), "top": self.refv(cid), "controller": self.s.cards[b as usize].controller}));
                }
                if let Some((h, hl)) = host {
                    out[0]["host"] = h;
                    out[0]["host_lki"] = hl;
                }
                let lki0 = out[0]["lki"].clone();
                for (u, ul) in under_lkis {
                    // 一緒に離れた下のカードにも move レコード（宿主の移動直前の姿を host / host_lki に載せる）
                    if self.s.cards[u as usize].zone != to {
                        continue;
                    }
                    let mut r = json!({"ev": "move", "subject": self.refv(u), "lki": ul, "from": from, "to": to, "reason": reason,
                        "controller": ul["controller"], "host": lki0["ref"], "host_lki": lki0});
                    for k in ["cause", "cause_defn", "cause_kind"] {
                        if let Some(v) = ev.get(k) {
                            if v.as_str().map_or(false, |x| !x.is_empty()) {
                                r[k] = v.clone();
                            }
                        }
                    }
                    if let Some(b) = ev.get("by") {
                        if !b.is_null() {
                            r["by"] = b.clone();
                        }
                    }
                    out.push(r);
                }
                Ok(out)
            }
            "cast" | "turn_start" | "turn_end" | "attack" | "block" | "battle_start" | "battle_win" | "battle_lose" | "battle_end" | "attack_end" | "break" | "attack_unblocked" | "break_before" => {
                Ok(vec![ev.clone()])
            }
            other => uns(format!("event {}", other)),
        }
    }

    /// 山札の最後の1枚が離れた瞬間を記録する（104.2b）
    fn note_deck(&mut self, cid: i64) {
        let c = &self.s.cards[cid as usize];
        if c.zone == "deck" && self.s.zones["deck"][c.owner as usize].is_empty() && !self.s.deck_emptied.contains(&c.owner) {
            let o = c.owner;
            self.s.deck_emptied.push(o);
        }
    }

    /// イベントを通さない移動（Python 版 _raw_move の、plain の対戦で通る部分）
    /// 進化: base（とその下）を top の下に重ねる（801.1, 801.2）。more は2枚目以降の進化元
    fn stack(&mut self, top: i64, base: i64, more: bool) {
        let old = self.refv(base);
        let new0 = self.refv(top);
        // 進化元の EXライフシールドは進化後のクリーチャーに引き継がれる（Python と同じ）
        for p in 0..2usize {
            for si in 0..self.s.zones["shield"][p].len() {
                let sh = self.s.zones["shield"][p][si];
                if self.s.cards[sh as usize].exlife_of.as_ref() == Some(&old) {
                    self.s.cards[sh as usize].exlife_of = Some(new0.clone());
                }
            }
        }
        // 第304弾（Python と同じ）: 進化クロスギア: クロス先は束のトップだけが持つ
        if self.def(top).types.iter().any(|t| t == "cross_gear") && self.def(base).types.iter().any(|t| t == "cross_gear") {
            let bc = self.s.cards[base as usize].crossed.clone();
            self.s.cards[top as usize].crossed = bc;
            self.s.cards[base as usize].crossed = None;
        }
        let bunder = self.s.cards[base as usize].under.clone();
        let btapped = self.s.cards[base as usize].tapped;
        let mut nu = if more { self.s.cards[top as usize].under.clone() } else { vec![] };
        nu.push(base);
        nu.extend(bunder);
        for &u in &nu {
            self.s.cards[u as usize].top_of = top;
        }
        self.s.cards[base as usize].under.clear();
        let t = &mut self.s.cards[top as usize];
        t.under = nu;
        if more {   // 第231弾（Python と同じ）: 直接の進化元を順に記録
            if !t.stack_bases.contains(&base) {
                t.stack_bases.push(base);
            }
        } else {
            t.stack_bases = vec![base];
        }
        t.tapped = t.tapped || btapped;   // 第384弾（Python と同じ）: 入場タップと進化元の引き継ぎを合成
        t.entered_turn = -1;
        let new = self.refv(top);
        for ce in self.s.continuous.iter_mut() {
            if let Some(a) = ce["affected"].as_array_mut() {
                if a.contains(&old) {
                    a.push(new.clone());
                }
            }
        }
        for t_ in self.s.tasks.iter_mut() {   // 攻撃中のクリーチャーが進化しても攻撃は続く（801.2a）
            if t_["t"] == "attack" && t_["attacker"] == old {
                t_["attacker"] = new.clone();
            }
            // 第656弾（Python と同じ）: 防御側（攻撃先）が進化しても攻撃は続く
            if t_["t"] == "attack" && t_["target"] == old {
                t_["target"] = new.clone();
            }
        }
    }

    fn raw_move(&mut self, cid: i64, to: &str, position: &str, controller: Option<i64>) {
        {
            let tp = self.s.cards[cid as usize].top_of;
            if tp >= 0 {   // 下のカードだけが動く時は、上のカードの under から外す（メテオバーン等）
                self.s.cards[tp as usize].under.retain(|&x| x != cid);
            }
        }
        let (owner, from, held_from) = {
            let c = &self.s.cards[cid as usize];
            (c.owner as usize, c.zone.clone(), if c.zone == "hold" { c.entered_from.clone() } else { String::new() })
        };
        let idx = if self.shared(&from) { 0 } else { owner };
        if from == "hold" {
            self.s.hold.retain(|&x| x != cid);
        } else {
            let lst = self.s.zones.get_mut(from.as_str()).unwrap();
            if let Some(pos) = lst[idx].iter().position(|&x| x == cid) {
                lst[idx].remove(pos);
            }
        }
        if from != "hold" && !(to == "deck" && from == "deck") {
            self.note_deck(cid);
        }
        let multi = self.defs[cid as usize].civs.len() > 1;
        let twin = !self.defs[cid as usize].faces.is_empty();
        let public = self.rules.zone(to).public;
        {
            let turn = self.s.turn;
            if to == "bz" {
                self.s.seq += 1;
            }
            let seq = self.s.seq;
            let c = &mut self.s.cards[cid as usize];
            c.gen += 1;
            if to != "mana" {
                c.face_down = false;
            }
            c.zone = to.to_string();
            c.tapped = to == "mana" && multi;
            c.face_up = public;
            c.controller = controller.unwrap_or(c.owner);
            c.entered_turn = if to == "bz" { turn } else { -1 };
            c.entered_from = if to == "bz" { if held_from.is_empty() { from.clone() } else { held_from.clone() } } else { String::new() };   // Python と同じ（直前のゾーン）
            if to == "bz" {
                c.entered_seq = seq;
            }
            c.face = if to == "bz" && twin { 0 } else { -1 };   // ツインパクトはクリーチャー側としてバトルゾーンにある（810.4）
            c.under.clear();
            c.top_of = -1;
            c.exlife_of = None;
            c.sforce_of = None;
            c.fortifies = None;
            c.no_untap_next = false;
            c.hyper = false;
            c.flipped = false;   // 裏返しもゾーンを移ると表に戻る（Python と同じ）
            if to != "hand" && (from == "hand" || from == "hold") {
                c.strigger_off = false;   // S・トリガーの印は手札にある間だけ有効（Python と同じ）
                c.strigger_on = false;
            }
            c.stack_bases.clear();   // 第231弾（Python と同じ）: 直接の進化元の記録も消える
            c.sst = false;
            c.stp = false;
            c.odrive = false;
            c.odrive_civs.clear();
            c.summon_fuel.clear();
            c.summon_tapped.clear();
            c.bazurenda = 0;
            c.vivid = false;
        }
        let ordered = self.rules.zone(to).ordered;
        let didx = if self.shared(to) { 0 } else { owner };
        let dest = &mut self.s.zones.get_mut(to).unwrap()[didx];
        if ordered && position == "top" {
            dest.insert(0, cid);
        } else {
            dest.push(cid);
        }
    }

    /// 状況起因処理（plain では デッキ切れだけ）
    fn sba(&mut self) -> R<()> {
        if self.s.result.is_some() {
            return Ok(());
        }
        let mut out: Vec<i64> = self.s.deck_emptied.clone();
        for p in 0..2i64 {
            if self.s.zones["deck"][p as usize].is_empty() {
                out.push(p);
            }
        }
        out.sort();
        out.dedup();
        if !out.is_empty() {
            let loser = if out.len() == 2 { self.s.active } else { out[0] };
            self.s.result = Some(json!({"winner": 1 - loser, "reason": "deck_out", "turn": self.s.turn}));
            return Ok(());
        }
        let ts = self.sba_power_tasks();
        self.push(ts);
        Ok(())
    }

    /// パワー0以下のクリーチャーの破壊（703.4c）。破壊できずに残ったものは状態が動くまで繰り返さない（sba_held）
    fn sba_power_tasks(&mut self) -> Vec<Value> {
        if self.s.result.is_some() {
            return vec![];
        }
        let dead: Vec<Vec<i64>> = self.bz_tops(None).into_iter()
            .filter(|&c| self.is_creature_now(c) && self.power(c) <= 0)
            .map(|c| vec![c, self.s.cards[c as usize].gen]).collect();
        let held: Vec<Vec<i64>> = self.s.sba_held.iter().filter(|r| dead.contains(r)).cloned().collect();
        self.s.sba_held = held;
        let dead: Vec<Vec<i64>> = dead.into_iter().filter(|r| !self.s.sba_held.contains(r)).collect();
        if dead.is_empty() {
            return vec![];
        }
        for r in &dead {
            if !self.s.sba_held.contains(r) {
                self.s.sba_held.push(r.clone());
            }
        }
        vec![self.ev_task(dead.into_iter().map(|r| json!({"ev": "move", "subject": r, "to": "graveyard", "reason": "destroy", "sba": true})).collect())]
    }

    /// 期限の切れた継続的効果を消す。修整が切れてパワー0以下になったら、その場で破壊する
    fn expire(&mut self, duration: &str) -> R<()> {
        self.s.delayed.retain(|d| d["duration"] != json!(duration));
        let n = self.s.continuous.len();
        self.s.continuous.retain(|c| c["duration"] != json!(duration));
        if self.s.continuous.len() != n {
            self.sba()?;
        }
        Ok(())
    }
}
