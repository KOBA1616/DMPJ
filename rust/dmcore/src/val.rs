//! 汎用の値（serde_json::Value の代わり）。使い方と JSON の出力は同じで、配列・辞書・文字列を参照カウントで共有する。
//! 複製は参照を1つ増やすだけ、書き換える時だけ中身を写す（copy-on-write）。辞書の鍵は一度だけ確保して使い回す。
//! エンジンの進行の書き方（t["i"]、get、json! など）を変えずに、複製・確保・比較の時間を減らすための物。
use serde::de::{MapAccess, SeqAccess, Visitor};
use serde::ser::{SerializeMap, SerializeSeq};
use serde::{Deserialize, Deserializer, Serialize, Serializer};
use std::cell::RefCell;
use std::collections::HashSet;
use std::fmt;
use std::sync::{Arc, Mutex};

pub type Key = &'static str;

/// 鍵の文字列を一度だけ確保して返す。種類は語彙と、札の番号を含む鍵（exec_gate:番号:世代 など）で、
/// 1局の札の数と動いた回数で頭打ちになる（別の局も同じ鍵を使い回すので、局数には比例しない）
pub fn intern(s: &str) -> Key {
    static ALL: Mutex<Option<HashSet<Key>>> = Mutex::new(None);
    thread_local!(static NEAR: RefCell<HashSet<Key>> = RefCell::new(HashSet::new()));
    NEAR.with(|n| {
        if let Some(k) = n.borrow().get(s) {
            return *k;
        }
        let mut g = ALL.lock().unwrap();
        let all = g.get_or_insert_with(HashSet::new);
        let k = match all.get(s) {
            Some(k) => *k,
            None => {
                let k: Key = Box::leak(s.to_string().into_boxed_str());
                all.insert(k);
                k
            }
        };
        n.borrow_mut().insert(k);
        k
    })
}

#[derive(Clone)]
pub enum Str {
    Lit(&'static str),
    Shared(Arc<str>),
}
impl Str {
    #[inline]
    pub fn as_str(&self) -> &str {
        match self {
            Str::Lit(s) => s,
            Str::Shared(s) => s,
        }
    }
}

#[derive(Clone, Default)]
pub enum Value {
    #[default]
    Null,
    Bool(bool),
    Int(i64),
    UInt(u64), // i64 に入らない正の整数だけ
    Float(f64),
    Str(Str),
    Arr(Arc<Vec<Value>>),
    Obj(Arc<Map>),
}

/// 鍵の昇順に並んだ小さな辞書
#[derive(Clone, Default)]
pub struct Map {
    v: Vec<(Key, Value)>,
}

#[inline]
fn same(a: &str, b: &str) -> bool {
    a.len() == b.len() && (a.as_ptr() == b.as_ptr() || a.as_bytes() == b.as_bytes())
}

impl Map {
    pub fn new() -> Map {
        Map::default()
    }
    pub fn with_capacity(n: usize) -> Map {
        Map { v: Vec::with_capacity(n) }
    }
    pub fn len(&self) -> usize {
        self.v.len()
    }
    #[inline]
    fn pos(&self, k: &str) -> Option<usize> {
        if self.v.len() > 16 {
            return self.v.binary_search_by(|x| x.0.cmp(k)).ok();
        }
        self.v.iter().position(|x| same(x.0, k))
    }
    #[inline]
    pub fn get(&self, k: &str) -> Option<&Value> {
        self.pos(k).map(|i| &self.v[i].1)
    }
    pub fn get_mut(&mut self, k: &str) -> Option<&mut Value> {
        self.pos(k).map(|i| &mut self.v[i].1)
    }
    pub fn contains_key(&self, k: &str) -> bool {
        self.pos(k).is_some()
    }
    pub fn put(&mut self, k: Key, x: Value) -> Option<Value> {
        if self.v.len() > 16 {
            return match self.v.binary_search_by(|e| e.0.cmp(k)) {
                Ok(i) => Some(std::mem::replace(&mut self.v[i].1, x)),
                Err(i) => {
                    self.v.insert(i, (k, x));
                    None
                }
            };
        }
        // 後ろから場所を探す（書いた順がほぼ昇順のことが多い）
        let mut i = self.v.len();
        while i > 0 {
            match self.v[i - 1].0.cmp(k) {
                std::cmp::Ordering::Less => break,
                std::cmp::Ordering::Equal => return Some(std::mem::replace(&mut self.v[i - 1].1, x)),
                std::cmp::Ordering::Greater => i -= 1,
            }
        }
        self.v.insert(i, (k, x));
        None
    }
    pub fn insert(&mut self, k: impl AsRef<str>, x: Value) -> Option<Value> {
        self.put(intern(k.as_ref()), x)
    }
    pub fn or_null(&mut self, k: &str) -> &mut Value {
        let i = match self.pos(k) {
            Some(i) => i,
            None => {
                self.put(intern(k), Value::Null);
                self.pos(k).unwrap()
            }
        };
        &mut self.v[i].1
    }
    /// 鍵が無ければ x を入れて、その欄を返す
    pub fn entry_or(&mut self, k: &str, x: Value) -> &mut Value {
        if self.pos(k).is_none() {
            self.put(intern(k), x);
        }
        self.get_mut(k).unwrap()
    }
    pub fn remove(&mut self, k: &str) -> Option<Value> {
        self.pos(k).map(|i| self.v.remove(i).1)
    }
    pub fn clear(&mut self) {
        self.v.clear()
    }
    pub fn keys(&self) -> impl Iterator<Item = &Key> + '_ {
        self.v.iter().map(|x| &x.0)
    }
    pub fn values(&self) -> impl Iterator<Item = &Value> + '_ {
        self.v.iter().map(|x| &x.1)
    }
    pub fn iter(&self) -> MapIter<'_> {
        MapIter(self.v.iter())
    }
}
pub struct MapIter<'a>(std::slice::Iter<'a, (Key, Value)>);
impl<'a> Iterator for MapIter<'a> {
    type Item = (&'a Key, &'a Value);
    fn next(&mut self) -> Option<Self::Item> {
        self.0.next().map(|x| (&x.0, &x.1))
    }
}
impl<'a> IntoIterator for &'a Map {
    type Item = (&'a Key, &'a Value);
    type IntoIter = MapIter<'a>;
    fn into_iter(self) -> MapIter<'a> {
        self.iter()
    }
}

static NULL: Value = Value::Null;

impl Value {
    #[allow(non_snake_case)]
    pub fn Array(v: Vec<Value>) -> Value {
        Value::Arr(Arc::new(v))
    }
    #[allow(non_snake_case)]
    pub fn Object(m: Map) -> Value {
        Value::Obj(Arc::new(m))
    }
    #[allow(non_snake_case)]
    pub fn String(s: impl AsRef<str>) -> Value {
        Value::Str(Str::Shared(Arc::from(s.as_ref())))
    }
    pub fn get<I: Idx>(&self, i: I) -> Option<&Value> {
        i.at(self)
    }
    pub fn get_mut(&mut self, k: &str) -> Option<&mut Value> {
        self.as_object_mut().and_then(|m| m.get_mut(k))
    }
    pub fn as_str(&self) -> Option<&str> {
        if let Value::Str(s) = self { Some(s.as_str()) } else { None }
    }
    pub fn as_i64(&self) -> Option<i64> {
        if let Value::Int(n) = self { Some(*n) } else { None }
    }
    pub fn as_u64(&self) -> Option<u64> {
        match self {
            Value::Int(n) => u64::try_from(*n).ok(),
            Value::UInt(n) => Some(*n),
            _ => None,
        }
    }
    pub fn as_f64(&self) -> Option<f64> {
        match self {
            Value::Int(n) => Some(*n as f64),
            Value::UInt(n) => Some(*n as f64),
            Value::Float(x) => Some(*x),
            _ => None,
        }
    }
    pub fn as_bool(&self) -> Option<bool> {
        if let Value::Bool(b) = self { Some(*b) } else { None }
    }
    pub fn as_array(&self) -> Option<&Vec<Value>> {
        if let Value::Arr(a) = self { Some(a) } else { None }
    }
    pub fn as_array_mut(&mut self) -> Option<&mut Vec<Value>> {
        if let Value::Arr(a) = self { Some(Arc::make_mut(a)) } else { None }
    }
    pub fn as_object(&self) -> Option<&Map> {
        if let Value::Obj(a) = self { Some(a) } else { None }
    }
    pub fn as_object_mut(&mut self) -> Option<&mut Map> {
        if let Value::Obj(a) = self { Some(Arc::make_mut(a)) } else { None }
    }
    pub fn is_null(&self) -> bool {
        matches!(self, Value::Null)
    }
    pub fn is_array(&self) -> bool {
        matches!(self, Value::Arr(_))
    }
    pub fn is_object(&self) -> bool {
        matches!(self, Value::Obj(_))
    }
    pub fn is_string(&self) -> bool {
        matches!(self, Value::Str(_))
    }
    pub fn is_number(&self) -> bool {
        matches!(self, Value::Int(_) | Value::UInt(_) | Value::Float(_))
    }
}

impl PartialEq for Value {
    fn eq(&self, o: &Value) -> bool {
        match (self, o) {
            (Value::Null, Value::Null) => true,
            (Value::Bool(a), Value::Bool(b)) => a == b,
            (Value::Int(a), Value::Int(b)) => a == b,
            (Value::UInt(a), Value::UInt(b)) => a == b,
            (Value::Float(a), Value::Float(b)) => a == b,
            (Value::Str(a), Value::Str(b)) => same(a.as_str(), b.as_str()),
            (Value::Arr(a), Value::Arr(b)) => Arc::ptr_eq(a, b) || a == b,
            (Value::Obj(a), Value::Obj(b)) => Arc::ptr_eq(a, b) || a == b,
            _ => false,
        }
    }
}
impl PartialEq for Map {
    fn eq(&self, o: &Map) -> bool {
        self.v.len() == o.v.len() && self.v.iter().zip(&o.v).all(|(a, b)| same(a.0, b.0) && a.1 == b.1)
    }
}
impl PartialEq<str> for Value {
    fn eq(&self, o: &str) -> bool {
        self.as_str().map_or(false, |s| same(s, o))
    }
}
impl PartialEq<&str> for Value {
    fn eq(&self, o: &&str) -> bool {
        *self == **o
    }
}
impl PartialEq<String> for Value {
    fn eq(&self, o: &String) -> bool {
        *self == **o
    }
}
impl PartialEq<bool> for Value {
    fn eq(&self, o: &bool) -> bool {
        self.as_bool() == Some(*o)
    }
}
macro_rules! int_eq { ($($t:ty)*) => { $(impl PartialEq<$t> for Value {
    fn eq(&self, o: &$t) -> bool { matches!(self, Value::Int(n) if *n as i128 == *o as i128) }
})* } }
int_eq!(i32 i64 usize);
impl PartialEq<bool> for &Value {
    fn eq(&self, o: &bool) -> bool {
        **self == *o
    }
}
impl PartialEq<i32> for &Value {
    fn eq(&self, o: &i32) -> bool {
        **self == *o
    }
}

/// 添字（辞書の鍵か配列の番号）
pub trait Idx {
    fn at<'a>(&self, v: &'a Value) -> Option<&'a Value>;
    fn at_mut<'a>(&self, v: &'a mut Value) -> &'a mut Value;
}
impl Idx for str {
    #[inline]
    fn at<'a>(&self, v: &'a Value) -> Option<&'a Value> {
        if let Value::Obj(m) = v { m.get(self) } else { None }
    }
    fn at_mut<'a>(&self, v: &'a mut Value) -> &'a mut Value {
        if v.is_null() {
            *v = Value::Object(Map::new());
        }
        match v {
            Value::Obj(m) => Arc::make_mut(m).or_null(self),
            _ => panic!("辞書でない値に鍵 {self} で書こうとした"),
        }
    }
}
impl Idx for String {
    fn at<'a>(&self, v: &'a Value) -> Option<&'a Value> {
        self.as_str().at(v)
    }
    fn at_mut<'a>(&self, v: &'a mut Value) -> &'a mut Value {
        self.as_str().at_mut(v)
    }
}
impl Idx for usize {
    #[inline]
    fn at<'a>(&self, v: &'a Value) -> Option<&'a Value> {
        if let Value::Arr(a) = v { a.get(*self) } else { None }
    }
    fn at_mut<'a>(&self, v: &'a mut Value) -> &'a mut Value {
        match v {
            Value::Arr(a) => &mut Arc::make_mut(a)[*self],
            _ => panic!("配列でない値に番号 {self} で書こうとした"),
        }
    }
}
impl<T: Idx + ?Sized> Idx for &T {
    #[inline]
    fn at<'a>(&self, v: &'a Value) -> Option<&'a Value> {
        (**self).at(v)
    }
    fn at_mut<'a>(&self, v: &'a mut Value) -> &'a mut Value {
        (**self).at_mut(v)
    }
}
impl<I: Idx> std::ops::Index<I> for Value {
    type Output = Value;
    #[inline]
    fn index(&self, i: I) -> &Value {
        i.at(self).unwrap_or(&NULL)
    }
}
impl<I: Idx> std::ops::IndexMut<I> for Value {
    fn index_mut(&mut self, i: I) -> &mut Value {
        i.at_mut(self)
    }
}

impl Serialize for Value {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        match self {
            Value::Null => s.serialize_unit(),
            Value::Bool(b) => s.serialize_bool(*b),
            Value::Int(n) => s.serialize_i64(*n),
            Value::UInt(n) => s.serialize_u64(*n),
            Value::Float(x) => s.serialize_f64(*x),
            Value::Str(x) => s.serialize_str(x.as_str()),
            Value::Arr(a) => {
                let mut q = s.serialize_seq(Some(a.len()))?;
                for x in a.iter() {
                    q.serialize_element(x)?;
                }
                q.end()
            }
            Value::Obj(m) => m.serialize(s),
        }
    }
}
impl Serialize for Map {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        let mut q = s.serialize_map(Some(self.v.len()))?;
        for (k, x) in &self.v {
            q.serialize_entry(k, x)?;
        }
        q.end()
    }
}
struct Vis;
impl<'de> Visitor<'de> for Vis {
    type Value = Value;
    fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.write_str("JSON の値")
    }
    fn visit_unit<E>(self) -> Result<Value, E> {
        Ok(Value::Null)
    }
    fn visit_none<E>(self) -> Result<Value, E> {
        Ok(Value::Null)
    }
    fn visit_some<D: Deserializer<'de>>(self, d: D) -> Result<Value, D::Error> {
        d.deserialize_any(Vis)
    }
    fn visit_bool<E>(self, b: bool) -> Result<Value, E> {
        Ok(Value::Bool(b))
    }
    fn visit_i64<E>(self, n: i64) -> Result<Value, E> {
        Ok(Value::Int(n))
    }
    fn visit_u64<E>(self, n: u64) -> Result<Value, E> {
        Ok(i64::try_from(n).map_or(Value::UInt(n), Value::Int))
    }
    fn visit_f64<E>(self, x: f64) -> Result<Value, E> {
        Ok(Value::Float(x))
    }
    fn visit_str<E>(self, s: &str) -> Result<Value, E> {
        Ok(Value::String(s))
    }
    fn visit_seq<A: SeqAccess<'de>>(self, mut a: A) -> Result<Value, A::Error> {
        let mut v = Vec::with_capacity(a.size_hint().unwrap_or(0));
        while let Some(x) = a.next_element()? {
            v.push(x);
        }
        Ok(Value::Array(v))
    }
    fn visit_map<A: MapAccess<'de>>(self, mut a: A) -> Result<Value, A::Error> {
        let mut m = Map::new();
        while let Some((k, x)) = a.next_entry::<std::borrow::Cow<str>, Value>()? {
            m.insert(k, x);
        }
        Ok(Value::Object(m))
    }
}
impl<'de> Deserialize<'de> for Value {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Value, D::Error> {
        d.deserialize_any(Vis)
    }
}
impl<'de> Deserialize<'de> for Map {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Map, D::Error> {
        match d.deserialize_map(Vis)? {
            Value::Obj(m) => Ok(Arc::try_unwrap(m).unwrap_or_else(|m| (*m).clone())),
            _ => Ok(Map::new()),
        }
    }
}
impl fmt::Display for Value {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.write_str(&serde_json::to_string(self).map_err(|_| fmt::Error)?)
    }
}
impl fmt::Debug for Value {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        fmt::Display::fmt(self, f)
    }
}
impl fmt::Debug for Map {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.write_str(&serde_json::to_string(self).map_err(|_| fmt::Error)?)
    }
}

/// 書き換える時だけ中身を写す共有の箱。読み書きは中身と同じ書き方でできる
#[derive(Clone, Debug, PartialEq)]
pub struct Sh<T>(Arc<T>);
impl<T> Sh<T> {
    pub fn new(x: T) -> Sh<T> {
        Sh(Arc::new(x))
    }
}
impl<T> std::ops::Deref for Sh<T> {
    type Target = T;
    #[inline]
    fn deref(&self) -> &T {
        &self.0
    }
}
impl<T: Clone> std::ops::DerefMut for Sh<T> {
    #[inline]
    fn deref_mut(&mut self) -> &mut T {
        Arc::make_mut(&mut self.0)
    }
}
impl<T: Serialize> Serialize for Sh<T> {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        (**self).serialize(s)
    }
}
impl<'de, T: Deserialize<'de>> Deserialize<'de> for Sh<T> {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Sh<T>, D::Error> {
        T::deserialize(d).map(Sh::new)
    }
}

/// 使い回しの鍵を持つ BTreeMap 用の鍵
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub struct Name(pub Key);
impl std::borrow::Borrow<str> for Name {
    fn borrow(&self) -> &str {
        self.0
    }
}
impl Serialize for Name {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        s.serialize_str(self.0)
    }
}
impl<'de> Deserialize<'de> for Name {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Name, D::Error> {
        String::deserialize(d).map(|s| Name(intern(&s)))
    }
}

/// json!(式) の変換。値と参照のどちらでも受ける
pub trait ToVal {
    fn to_val(&self) -> Value;
}
/// json! の中の定数。文字列の定数は確保しない
pub trait Lit {
    fn lit(self) -> Value;
}
impl Lit for &'static str {
    fn lit(self) -> Value {
        Value::Str(Str::Lit(self))
    }
}
impl Lit for bool {
    fn lit(self) -> Value {
        Value::Bool(self)
    }
}
impl Lit for i64 {
    fn lit(self) -> Value {
        Value::Int(self)
    }
}
impl ToVal for Value {
    #[inline]
    fn to_val(&self) -> Value {
        self.clone()
    }
}
impl ToVal for Map {
    fn to_val(&self) -> Value {
        Value::Object(self.clone())
    }
}
impl ToVal for bool {
    fn to_val(&self) -> Value {
        Value::Bool(*self)
    }
}
macro_rules! int_val { ($($t:ty)*) => { $(impl ToVal for $t { fn to_val(&self) -> Value { Value::Int(*self as i64) } })* } }
int_val!(i32 i64 u32 usize);
impl ToVal for f64 {
    fn to_val(&self) -> Value {
        if self.is_finite() { Value::Float(*self) } else { Value::Null } // JSON に無い値は null（serde_json と同じ）
    }
}
impl ToVal for f32 {
    fn to_val(&self) -> Value {
        (*self as f64).to_val()
    }
}
impl ToVal for str {
    fn to_val(&self) -> Value {
        Value::String(self)
    }
}
impl ToVal for String {
    fn to_val(&self) -> Value {
        Value::String(self)
    }
}
impl<T: ToVal + ?Sized> ToVal for &T {
    fn to_val(&self) -> Value {
        (**self).to_val()
    }
}
impl<T: ToVal> ToVal for Option<T> {
    fn to_val(&self) -> Value {
        self.as_ref().map_or(Value::Null, |x| x.to_val())
    }
}
impl<T: ToVal> ToVal for [T] {
    fn to_val(&self) -> Value {
        Value::Array(self.iter().map(|x| x.to_val()).collect())
    }
}
impl<T: ToVal> ToVal for Vec<T> {
    fn to_val(&self) -> Value {
        self.as_slice().to_val()
    }
}
impl<T: ToVal, const N: usize> ToVal for [T; N] {
    fn to_val(&self) -> Value {
        self.as_slice().to_val()
    }
}
impl<A: ToVal, B: ToVal> ToVal for (A, B) {
    fn to_val(&self) -> Value {
        Value::Array(vec![self.0.to_val(), self.1.to_val()])
    }
}

/// serde_json::json! と同じ書き方で Value を作る
#[macro_export]
macro_rules! json {
    (null) => { $crate::val::Value::Null };
    ([ $($t:tt)* ]) => { $crate::val::Value::Array($crate::json!(@arr [] $($t)*)) };
    ({ $($t:tt)* }) => {{
        #[allow(unused_mut)]
        let mut m = $crate::val::Map::with_capacity(8);
        $crate::json!(@obj m $($t)*);
        $crate::val::Value::Object(m)
    }};
    // 配列の要素
    (@arr [$($e:expr,)*]) => { vec![$($e,)*] };
    (@arr [$($e:expr,)*] null $(, $($r:tt)*)?) => { $crate::json!(@arr [$($e,)* $crate::json!(null),] $($($r)*)?) };
    (@arr [$($e:expr,)*] [$($a:tt)*] $(, $($r:tt)*)?) => { $crate::json!(@arr [$($e,)* $crate::json!([$($a)*]),] $($($r)*)?) };
    (@arr [$($e:expr,)*] {$($a:tt)*} $(, $($r:tt)*)?) => { $crate::json!(@arr [$($e,)* $crate::json!({$($a)*}),] $($($r)*)?) };
    (@arr [$($e:expr,)*] $x:expr $(, $($r:tt)*)?) => { $crate::json!(@arr [$($e,)* $crate::json!($x),] $($($r)*)?) };
    // 辞書の項目
    (@obj $m:ident) => {};
    (@obj $m:ident $k:literal : null $(, $($r:tt)*)?) => { $m.put($k, $crate::val::Value::Null); $crate::json!(@obj $m $($($r)*)?) };
    (@obj $m:ident $k:literal : [$($a:tt)*] $(, $($r:tt)*)?) => { $m.put($k, $crate::json!([$($a)*])); $crate::json!(@obj $m $($($r)*)?) };
    (@obj $m:ident $k:literal : {$($a:tt)*} $(, $($r:tt)*)?) => { $m.put($k, $crate::json!({$($a)*})); $crate::json!(@obj $m $($($r)*)?) };
    (@obj $m:ident $k:literal : $x:expr $(, $($r:tt)*)?) => { $m.put($k, $crate::json!($x)); $crate::json!(@obj $m $($($r)*)?) };
    ($x:literal) => { $crate::val::Lit::lit($x) };
    ($x:expr) => { $crate::val::ToVal::to_val(&$x) };
}
