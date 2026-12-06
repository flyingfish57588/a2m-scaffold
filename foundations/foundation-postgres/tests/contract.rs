#![deny(unsafe_code)]

//! Documentation and public API compatibility contract checks.

use std::error::Error;
use std::path::PathBuf;

fn read_readme() -> Result<String, Box<dyn Error>> {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("README.md");
    Ok(std::fs::read_to_string(path)?)
}

// Traceability: TC-014
#[test]
fn readme_documents_curated_reexports_and_limits() -> Result<(), Box<dyn Error>> {
    let readme = read_readme()?;

    for expected in [
        "Migrator",
        "AssertSqlSafe",
        "query!",
        "重导出子集",
        "高级访问器",
    ] {
        assert!(readme.contains(expected), "README missing: {expected}");
    }

    Ok(())
}

// Traceability: TC-033
#[test]
fn readme_covers_required_operational_topics() -> Result<(), Box<dyn Error>> {
    let readme = read_readme()?;

    for expected in [
        "配置项、默认值与校验",
        "公开 API 与错误",
        "资源生命周期",
        "超时、取消、重试与健康检查",
        "迁移执行",
        "TLS",
        "测试与故障模拟",
    ] {
        assert!(readme.contains(expected), "README missing: {expected}");
    }

    Ok(())
}

// Traceability: TC-034
#[test]
fn readme_documents_compatibility_policy() -> Result<(), Box<dyn Error>> {
    let readme = read_readme()?;

    for expected in ["#[non_exhaustive]", "兼容原则", "SQLx 大版本"] {
        assert!(readme.contains(expected), "README missing: {expected}");
    }
    assert!(readme.contains("不承诺跨 SQLx 大版本稳定"));

    Ok(())
}
