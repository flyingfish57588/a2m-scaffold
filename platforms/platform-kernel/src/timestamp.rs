//! 平台统一 UTC 时间戳。
//!
//! `UtcTimestamp` 由 `kernel` 唯一拥有，表示一个 UTC 瞬间，精度为微秒。
//!
//! ## 解析与输出
//!
//! - 输入接受 RFC 3339 日期时间及合法时区偏移；
//! - 允许 `T/t`、`Z/z`；
//! - 小数秒允许 0～6 位，超过 6 位拒绝，不做舍入；
//! - 拒绝闰秒 `:60`；
//! - 接受 `-00:00`，按 UTC 瞬间处理，不保留“未知本地偏移”标记；
//! - 输出统一为 UTC，固定六位小数，大写 `T`/`Z`。
//!
//! ## 设计边界
//!
//! 本类型只表示 UTC 时间点，不承担 `Instant`、`Duration`、本地时间或日历排程职责。
//! 当前时钟由 `Clock` 提供；[`UtcTimestamp::try_from_system_time`] 只做受控转换，
//! 不读取时钟，也不对业务时间做合理性判断。

use std::{
    fmt,
    str::FromStr,
    time::{SystemTime, UNIX_EPOCH},
};

use chrono::{DateTime, Datelike, FixedOffset, NaiveDate, NaiveDateTime, NaiveTime, Timelike, Utc};
use serde::{Deserialize, Deserializer, Serialize, Serializer, de::Error as DeError};
use thiserror::Error;

/// UTC 时间戳输入错误。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Error)]
pub enum TimestampError {
    /// 输入不符合 RFC 3339 的基本结构。
    #[error("时间戳必须使用 RFC 3339 格式")]
    InvalidFormat,

    /// 日期、时间或时区偏移不合法。
    #[error("时间戳包含非法日期、时间或时区偏移")]
    InvalidDateTime,

    /// 小数秒超过内部微秒精度。
    #[error("时间戳小数秒超过微秒精度")]
    FractionalPrecisionExceeded,

    /// RFC 3339 闰秒 `:60` 不在本类型支持范围内。
    #[error("时间戳不允许使用闰秒")]
    LeapSecond,

    /// 时间点超出本类型支持的年份范围。
    #[error("时间戳超出支持的年份范围")]
    OutOfRange,
}

/// 平台统一 UTC 时间戳。
///
/// 内部使用 `chrono::DateTime<Utc>`，但只通过受控解析或
/// [`UtcTimestamp::try_from_system_time`] 构造，保证：
///
/// - 始终为 UTC；
/// - 精度为微秒；
/// - 年份位于 `0000..=9999`，可稳定输出四位年份的 RFC 3339 字符串；
/// - 不提供 `Default`，不存在自然默认时间。
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct UtcTimestamp(DateTime<Utc>);

impl UtcTimestamp {
    /// 从系统时间受控转换为 UTC 时间戳。
    ///
    /// 这是 `Clock::now() -> SystemTime` 的配套转换入口。
    /// 小于微秒的精度会被截断，不做舍入。
    ///
    /// 时间点超出 `0000..=9999` 年范围时返回
    /// [`TimestampError::OutOfRange`]。
    pub fn try_from_system_time(value: SystemTime) -> Result<Self, TimestampError> {
        let micros: i128 = match value.duration_since(UNIX_EPOCH) {
            Ok(duration) => {
                i128::from(duration.as_secs()) * 1_000_000 + i128::from(duration.subsec_micros())
            }
            Err(error) => {
                let duration = error.duration();

                -(i128::from(duration.as_secs()) * 1_000_000 + i128::from(duration.subsec_micros()))
            }
        };

        let micros = i64::try_from(micros).map_err(|_| TimestampError::OutOfRange)?;

        let datetime =
            DateTime::<Utc>::from_timestamp_micros(micros).ok_or(TimestampError::OutOfRange)?;

        if !(0..=9999).contains(&datetime.year()) {
            return Err(TimestampError::OutOfRange);
        }

        Ok(Self(datetime))
    }

    /// 按 RFC 3339 解析 UTC 时间戳。
    ///
    /// 输入可以携带任意合法时区偏移，解析后统一转换为 UTC。
    pub fn try_from_rfc3339(value: &str) -> Result<Self, TimestampError> {
        parse_rfc3339(value).map(Self)
    }

    /// 返回 Unix 纪元以来的微秒数。
    ///
    /// 该值可用于存储或比较，不改变本类型的 UTC 语义。
    pub const fn timestamp_micros(&self) -> i64 {
        self.0.timestamp_micros()
    }
}

impl FromStr for UtcTimestamp {
    type Err = TimestampError;

    fn from_str(value: &str) -> Result<Self, Self::Err> {
        Self::try_from_rfc3339(value)
    }
}

impl fmt::Display for UtcTimestamp {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        let datetime = self.0;

        write!(
            formatter,
            "{:04}-{:02}-{:02}T{:02}:{:02}:{:02}.{:06}Z",
            datetime.year(),
            datetime.month(),
            datetime.day(),
            datetime.hour(),
            datetime.minute(),
            datetime.second(),
            datetime.timestamp_subsec_micros(),
        )
    }
}

impl Serialize for UtcTimestamp {
    fn serialize<S>(&self, serializer: S) -> Result<S::Ok, S::Error>
    where
        S: Serializer,
    {
        serializer.collect_str(self)
    }
}

impl<'de> Deserialize<'de> for UtcTimestamp {
    fn deserialize<D>(deserializer: D) -> Result<Self, D::Error>
    where
        D: Deserializer<'de>,
    {
        let value = String::deserialize(deserializer)?;

        value.parse().map_err(D::Error::custom)
    }
}

/// 解析 RFC 3339 日期时间并转换为 UTC。
fn parse_rfc3339(value: &str) -> Result<DateTime<Utc>, TimestampError> {
    let bytes = value.as_bytes();

    // 最短合法输入为 `YYYY-MM-DDTHH:MM:SSZ`。
    if bytes.len() < 20 {
        return Err(TimestampError::InvalidFormat);
    }

    if bytes[4] != b'-' || bytes[7] != b'-' {
        return Err(TimestampError::InvalidFormat);
    }

    let year = parse_digits(&bytes[0..4])?;
    let month = parse_digits(&bytes[5..7])?;
    let day = parse_digits(&bytes[8..10])?;

    if bytes[10] != b'T' && bytes[10] != b't' {
        return Err(TimestampError::InvalidFormat);
    }

    if bytes[13] != b':' || bytes[16] != b':' {
        return Err(TimestampError::InvalidFormat);
    }

    let hour = parse_digits(&bytes[11..13])?;
    let minute = parse_digits(&bytes[14..16])?;
    let second = parse_digits(&bytes[17..19])?;

    if second == 60 {
        return Err(TimestampError::LeapSecond);
    }

    let mut index = 19;
    let micros = if bytes.get(index).copied() == Some(b'.') {
        index += 1;

        let start = index;

        while index < bytes.len() && bytes[index].is_ascii_digit() {
            index += 1;
        }

        let digits = index - start;

        if digits == 0 {
            return Err(TimestampError::InvalidFormat);
        }

        if digits > 6 {
            return Err(TimestampError::FractionalPrecisionExceeded);
        }

        let mut fraction = parse_digits(&bytes[start..index])?;

        for _ in digits..6 {
            fraction = fraction
                .checked_mul(10)
                .ok_or(TimestampError::InvalidFormat)?;
        }

        fraction
    } else {
        0
    };

    let offset_seconds = match bytes.get(index).copied() {
        Some(b'Z') | Some(b'z') => {
            index += 1;

            0i32
        }
        Some(sign @ (b'+' | b'-')) => {
            if bytes.len() != index + 6 {
                return Err(TimestampError::InvalidFormat);
            }

            if bytes[index + 3] != b':' {
                return Err(TimestampError::InvalidFormat);
            }

            let offset_hour = parse_digits(&bytes[index + 1..index + 3])?;
            let offset_minute = parse_digits(&bytes[index + 4..index + 6])?;

            if offset_hour > 23 || offset_minute > 59 {
                return Err(TimestampError::InvalidDateTime);
            }

            let seconds = (offset_hour * 3600 + offset_minute * 60) as i32;

            index += 6;

            if sign == b'-' { -seconds } else { seconds }
        }
        _ => return Err(TimestampError::InvalidFormat),
    };

    if index != bytes.len() {
        return Err(TimestampError::InvalidFormat);
    }

    let date =
        NaiveDate::from_ymd_opt(year as i32, month, day).ok_or(TimestampError::InvalidDateTime)?;

    let time = NaiveTime::from_hms_micro_opt(hour, minute, second, micros)
        .ok_or(TimestampError::InvalidDateTime)?;

    let naive = NaiveDateTime::new(date, time);

    let offset = FixedOffset::east_opt(offset_seconds).ok_or(TimestampError::InvalidDateTime)?;

    let datetime = naive
        .and_local_timezone(offset)
        .single()
        .ok_or(TimestampError::InvalidDateTime)?;

    let utc = datetime.with_timezone(&Utc);

    // 偏移换算后仍需保证输出可以稳定表示为四位年份。
    if !(0..=9999).contains(&utc.year()) {
        return Err(TimestampError::OutOfRange);
    }

    Ok(utc)
}

/// 解析固定长度的 ASCII 十进制数字。
fn parse_digits(bytes: &[u8]) -> Result<u32, TimestampError> {
    if bytes.is_empty() {
        return Err(TimestampError::InvalidFormat);
    }

    let mut value = 0u32;

    for &byte in bytes {
        if !byte.is_ascii_digit() {
            return Err(TimestampError::InvalidFormat);
        }

        value = value
            .checked_mul(10)
            .and_then(|current| current.checked_add(u32::from(byte - b'0')))
            .ok_or(TimestampError::InvalidFormat)?;
    }

    Ok(value)
}
