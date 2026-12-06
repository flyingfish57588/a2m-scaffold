//! Explicit tracing hooks with low-cardinality fields.

use tracing::Span;

use crate::error::PostgresError;

pub(crate) fn operation_span(operation: &'static str) -> Span {
    tracing::debug_span!(
        "postgres.operation",
        db.system = "postgresql",
        db.operation = operation
    )
}

pub(crate) fn record_error(span: &Span, error: &PostgresError) {
    tracing::debug!(
        parent: span,
        error.kind = error.kind().as_str(),
        "postgres operation failed"
    );
}

#[cfg(test)]
mod tests {
    use super::operation_span;

    // Traceability: TC-023
    #[test]
    fn creates_low_cardinality_span() {
        let span = operation_span("connect");
        span.in_scope(|| {});
    }
}
