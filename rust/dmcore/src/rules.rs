//! ルール・カード定義（Python 側 dmsim/engine/rustcore.py の rules_bundle が書き出す JSON を読む）。
//! 段階1では「plain」なカード（能力・キーワード・特殊な札の仕組みを一切持たないクリーチャー）だけを動かす。
//! plain でないカードが対戦に入っていたら、open の時点で Unsupported を返す（落とさず、移植の進み具合として数える）。
use serde::Deserialize;
use std::hash::{BuildHasherDefault, Hasher};

/// 短い文字列の鍵（カードID・行動名）を引くための軽いハッシュ（FxHash と同じ混ぜ方）。鍵は自前のデータだけなので衝突攻撃は考えない
#[derive(Default, Clone)]
pub struct FastHasher(u64);
impl Hasher for FastHasher {
    fn write(&mut self, bytes: &[u8]) {
        for ch in bytes.chunks(8) {
            let mut b = [0u8; 8];
            b[..ch.len()].copy_from_slice(ch);
            self.0 = (self.0.rotate_left(5) ^ u64::from_le_bytes(b)).wrapping_mul(0x517c_c1b7_2722_0a95);
        }
    }
    fn finish(&self) -> u64 {
        self.0 ^ (self.0 >> 32)
    }
}
pub type HashMap<K, V> = std::collections::HashMap<K, V, BuildHasherDefault<FastHasher>>;

fn arc_cards<'de, D: serde::Deserializer<'de>>(d: D) -> Result<HashMap<String, std::sync::Arc<CardDef>>, D::Error> {
    let m: HashMap<String, CardDef> = Deserialize::deserialize(d)?;
    Ok(m.into_iter().map(|(k, v)| (k, std::sync::Arc::new(v))).collect())
}

#[derive(Deserialize, Clone, Debug)]
pub struct CardDef {
    pub name: String,
    pub civs: Vec<String>,
    pub cost: i64,
    pub power: i64,
    pub mana: i64,
    #[serde(default)]
    pub plain: bool,
    #[serde(default)]
    pub types: Vec<String>,
    #[serde(default)]
    pub races: Vec<String>,
    #[serde(default)]
    pub ace: bool,                          // ACEタマシード（4つ以上でバトルゾーンでもクリーチャー）
    #[serde(default)]
    pub hyper: bool,                        // ハイパー化（メインステップに他のクリーチャーを1体タップしてハイパーモードにできる）
    #[serde(default)]
    pub over_hyper: bool,                   // OVERハイパー化（2体タップ）
    #[serde(default)]
    pub mods_out: Vec<crate::val::Value>,   // 常在型の mod 一覧 {affects, if?, mod}（自分への条件つき付与と、他の札に及ぶ player_rush・付与・コスト増減）
    #[serde(default)]
    pub keywords: Vec<String>,
    #[serde(default)]
    pub abil: Vec<crate::val::Value>,
    #[serde(default)]
    pub allow: Vec<String>,
    #[serde(default)]
    pub deny: Vec<String>,
    #[serde(default)]
    pub breaks: Vec<i64>,
    #[serde(default)]
    pub shield_allow: Vec<String>,
    #[serde(default)]
    pub allow_x: Vec<crate::val::Value>,   // 辞書形の allow（無条件の禁止があって効かないもの。特性に並べるだけ）
    #[serde(default)]
    pub deny_x: Vec<crate::val::Value>,   // 相手側のカードで決まる禁止 {action, other}
    #[serde(default)]
    pub power_when: Vec<crate::val::Value>,   // {amount, when, opponent_filter?}
    #[serde(default)]
    pub battle_power: Vec<crate::val::Value>, // {amount, only?, opponent_filter?}
    #[serde(default)]
    pub battle_ind: bool,
    #[serde(default)]
    pub battle_ind_blocking: bool,
    #[serde(default)]
    pub battle_ind_filters: Vec<crate::val::Value>,
    #[serde(default)]
    pub flags: Vec<String>,   // 自身の真偽の特性（must_be_blocked / unblockable_vs_creatures）
    #[serde(default)]
    pub power_if: Vec<(crate::val::Value, i64)>,   // 条件つきのパワー修整（条件, 修整値）
    #[serde(default)]
    pub deny_if: Vec<(crate::val::Value, Vec<String>)>,   // 条件つきの自分への禁止（条件, 禁止する行動）
    #[serde(default)]
    pub shield_allow_if: Vec<crate::val::Value>,   // シールドゾーンで条件を満たす間だけ S・トリガーを得る条件（grant: s_trigger の if）
    #[serde(default)]
    pub spell: Vec<crate::val::Value>,      // 呪文の効果（plain な呪文だけ。Python の CardDef.spell）
    #[serde(default)]
    pub zt: bool,                           // バトルゾーン以外で働く誘発型能力を持つ（Python の zone_trigger_defs）
    #[serde(default = "default_resolve_to")]
    pub resolve_to: String,                 // 呪文の解決後の置き場所（チャージャーは mana）
    #[serde(default)]
    pub faces: Vec<CardDef>,
    #[serde(default)]
    pub evolve_from: Option<crate::val::Value>,   // 進化元の条件（zone を除く filter）。進化でなければ None
    #[serde(default)]
    pub evolve_zone: String,
    #[serde(default)]
    pub evolve_count: i64,
    #[serde(default)]
    pub evolve_any: bool,
    #[serde(default)]
    pub cost_reduce_per_evo: i64,                // ツインパクトの面（0: クリーチャー側, 1: 呪文側。810）
    #[serde(skip)]
    index: std::sync::OnceLock<AbilIndex>,       // 能力の種類の索引（最初に使う時に作る）
}

/// 定義の能力リストから作る索引（対局中は変わらない）。候補から外すためだけに使い、当たるかどうかの判定は従来どおり能力の JSON で行う
#[derive(Clone, Debug, Default)]
struct AbilIndex {
    trigger_events: Vec<String>,   // 誘発型能力の when.event（各面の能力も含む）
    gain: bool,                    // 常在型の mod.gain を持つ
    replace: bool,                 // 置換型を持つ
}

impl CardDef {
    fn index(&self) -> &AbilIndex {
        self.index.get_or_init(|| {
            let mut ix = AbilIndex::default();
            for ab in self.abil.iter().chain(self.faces.iter().flat_map(|f| f.abil.iter())) {
                match ab["kind"].as_str().unwrap_or("") {
                    "trigger" => {
                        let e = ab["when"]["event"].as_str().unwrap_or("").to_string();
                        if !ix.trigger_events.contains(&e) {
                            ix.trigger_events.push(e);
                        }
                    }
                    "static" => ix.gain |= ab["mod"].get("gain").is_some(),
                    "replace" => ix.replace = true,
                    _ => {}
                }
            }
            ix
        })
    }
    pub fn has_trigger_on(&self, event: &str) -> bool {
        self.index().trigger_events.iter().any(|e| e == event)
    }
    pub fn has_gain(&self) -> bool {
        self.index().gain
    }
    pub fn has_replace(&self) -> bool {
        self.index().replace
    }
}

#[derive(Deserialize, Clone, Debug)]
pub struct ZoneDef {
    pub public: bool,
    pub ordered: bool,
    pub shared: bool,
}

#[derive(Deserialize, Clone, Debug)]
pub struct Rules {
    pub actions: HashMap<String, bool>, // 各 action の既定（permits の既定値）
    pub zones: Vec<(String, ZoneDef)>,
    pub steps: Vec<String>,
    #[serde(deserialize_with = "arc_cards")]
    pub cards: HashMap<String, std::sync::Arc<CardDef>>,
    #[serde(default)]
    pub zt_zones: Vec<String>,              // zone_trigger_defs の全ゾーン（並びは Python と同じ sorted）
    #[serde(skip)]
    pub any_out: std::sync::OnceLock<bool>, // mods_out を持つ札が1枚でもあるか（最初に使う時に数える）
}

impl Rules {
    pub fn has_mods_out(&self) -> bool {
        *self.any_out.get_or_init(|| self.cards.values().any(|d| !d.mods_out.is_empty()))
    }
    pub fn zone(&self, name: &str) -> &ZoneDef {
        &self.zones.iter().find(|(n, _)| n == name).expect("zone").1
    }
}

fn default_resolve_to() -> String {
    "graveyard".to_string()
}
