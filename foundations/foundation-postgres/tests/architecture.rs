#![deny(unsafe_code)]

//! Architecture constraints enforced from the crate manifests.

use std::error::Error;
use std::io;
use std::path::PathBuf;

// Traceability: TC-032
#[test]
fn crate_depends_only_on_approved_third_party_libraries() -> Result<(), Box<dyn Error>> {
    let manifest_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let manifest = std::fs::read_to_string(manifest_dir.join("Cargo.toml"))?;
    let dependencies = manifest.split("[dependencies]").nth(1).unwrap_or("");

    for forbidden in [
        "platform-kernel",
        "foundation-",
        "platform-",
        "bc-",
        "bff-gateway",
    ] {
        assert!(
            !dependencies.contains(forbidden),
            "forbidden project dependency: {forbidden}"
        );
    }
    for required in ["sqlx", "thiserror", "tokio", "tracing", "zeroize"] {
        assert!(
            dependencies.contains(required),
            "required third-party dependency missing: {required}"
        );
    }

    Ok(())
}

// Traceability: TC-032
#[test]
fn workspace_enforces_unsafe_and_float_red_lines() -> Result<(), Box<dyn Error>> {
    let manifest_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let workspace_root = manifest_dir
        .parent()
        .and_then(|path| path.parent())
        .ok_or_else(|| io::Error::new(io::ErrorKind::NotFound, "workspace root not found"))?;
    let manifest = std::fs::read_to_string(workspace_root.join("Cargo.toml"))?;

    assert!(manifest.contains("unsafe_code = \"forbid\""));
    assert!(manifest.contains("float_arithmetic = \"deny\""));
    assert!(manifest.contains("unwrap_used = \"deny\""));
    assert!(manifest.contains("expect_used = \"deny\""));

    Ok(())
}
