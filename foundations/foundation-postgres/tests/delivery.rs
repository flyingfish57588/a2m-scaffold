#![deny(unsafe_code)]

//! Delivery-level checks for unit-test coverage and CI service configuration.

use std::error::Error;
use std::io;
use std::path::PathBuf;

fn crate_root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
}

fn workspace_root() -> Result<PathBuf, Box<dyn Error>> {
    crate_root()
        .parent()
        .and_then(|path| path.parent())
        .map(PathBuf::from)
        .ok_or_else(|| io::Error::new(io::ErrorKind::NotFound, "workspace root not found").into())
}

// Traceability: TC-025
#[test]
fn unit_suite_covers_required_boundaries() -> Result<(), Box<dyn Error>> {
    let source = crate_root().join("src");
    let expected_tests: [(&str, &[&str]); 4] = [
        (
            "config.rs",
            &[
                "valid_configuration_builds",
                "missing_required_field_is_rejected",
                "invalid_pool_limits_are_rejected",
                "zero_timeout_is_rejected",
                "defaults_match_design",
                "debug_redacts_password",
            ],
        ),
        (
            "error.rs",
            &[
                "maps_driver_categories",
                "debug_and_display_do_not_leak_diagnostics",
                "retryable_classification_is_stable",
            ],
        ),
        (
            "credential.rs",
            &["debug_redacts_secret", "explicit_accessor_returns_secret"],
        ),
        (
            "retry.rs",
            &[
                "default_policy_does_not_retry",
                "rejects_invalid_policy",
                "caps_exponential_backoff",
                "retries_only_transient_errors_and_respects_attempt_limit",
            ],
        ),
    ];

    for (file, test_names) in expected_tests {
        let text = std::fs::read_to_string(source.join(file))?;
        for test_name in test_names {
            assert!(
                text.contains(test_name),
                "{file} is missing required boundary test {test_name}"
            );
        }
    }

    Ok(())
}

// Traceability: TC-031
#[test]
fn ci_postgres_service_is_configured() -> Result<(), Box<dyn Error>> {
    let workflow = std::fs::read_to_string(
        workspace_root()?.join(".github/workflows/repository-quality.yml"),
    )?;

    for expected in [
        "postgres:17.9-alpine",
        "pg_isready",
        "TEST_DATABASE_URL",
        "--features integration-tests",
    ] {
        assert!(
            workflow.contains(expected),
            "CI workflow is missing PostgreSQL integration configuration: {expected}"
        );
    }

    Ok(())
}
