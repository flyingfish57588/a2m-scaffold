# G4 trusted approver identities

This directory is the trust anchor for signed G4 implementation approvals.

- `approvers.txt` uses one entry per line: `FULL_OPENPGP_FINGERPRINT|CANONICAL_APPROVER_ID`. The identifier should be a stable, human-owned account such as `github:username` or a verified organizational identity; it is not an arbitrary display name. Comments begin with `#`.
- `keys/<fingerprint>.asc` contains the corresponding public key. The fingerprint must be verified out-of-band by a repository/security owner.
- The signer fingerprint from the detached GPG signature must match an allowlisted fingerprint, and the signed `approved_by` value must exactly match the canonical identity bound to that fingerprint. Editing the display name in JSON cannot impersonate another approver.
- The allowlist and public keys are loaded from the PR/push **base commit**, never from the proposed head. A PR cannot add its own key and use it to approve its own code changes.
- Keep this directory protected by repository rules and mandatory review from repository/security owners. Configure GitHub CODEOWNERS/Rulesets so changes to `.github/g4-approvers/**`, `.github/workflows/**`, `.github/rulesets/**`, all repository governance scripts under the protected `scripts/{authorization,ci,architecture,code,context,docs,lib,project-map,quality,security,traceability,workflow}/` directories, `harness/templates/**`, `docs/architecture/**`, `docs/engineering/**`, `docs/process/**`, `docs/security/**`, `AGENTS.md`, `.github/rulesets/**` and active `.github/CODEOWNERS` require review by designated maintainers. The repository owner must replace the illustrative entries in `.github/CODEOWNERS.example` with real GitHub users/teams and activate the file as `.github/CODEOWNERS`. Add or revoke identities only in a separately reviewed change to the protected default branch.
- An empty allowlist is fail-closed: protected code changes cannot pass the G4 diff gate until at least one trusted approver identity and public key have been configured.

## Configure an approver

1. Verify the person's identity and public-key fingerprint out-of-band.
2. Export the public key and commit it as `keys/<FULL_FINGERPRINT>.asc`. Never commit a private key.
3. Add exactly one line to `approvers.txt`, for example `0123456789ABCDEF0123456789ABCDEF01234567|github:project-owner`. The example fingerprint is illustrative only and must not be copied.
4. Merge the trust-anchor change through a separately reviewed PR protected by repository rules.

## Approve a Feature implementation

1. Complete G1–G3 and approve the exact Task Plan/traceability baselines.
2. Generate an unsigned draft with `scripts/authorization/prepare_g4_approval.py`.
3. A trusted human reviews the scope, fills `approved_by` with the exact canonical identity, `approved_by_fingerprint` with their allowlisted fingerprint, `approved_at` and `expires_at` with timezone-aware timestamps, and sets `status` to `approved`.
4. The trusted human signs the exact JSON bytes with GPG, producing `g4-approval.json.asc`. The signed artifact and signature must be merged to the protected base branch **before** any protected source/configuration change is proposed in a later PR.
5. The workflow validator checks the cryptographic signature, canonical identity, expiry, plan/traceability digests, Task path allowlists, approved workflow state and actual Git diff.

The signature authenticates the approval record; it does not grant production access, deployment rights, or OP-3 authority. Those remain separate, task-specific authorizations under SEC-001.

## Protected trust-root maintenance environment

Configure a GitHub Environment named `trust-root-maintenance` in repository settings before changing any trust-root or CI-control file. Configure required reviewers to the repository/security owners, disable self-review where the platform setting is available, and prevent administrator bypass according to repository policy. The repository-quality workflow dynamically selects this environment when the trusted base-commit classifier detects a trust-root path change. The environment approval happens before the repository-policy job runs the base-commit `validate_trust_root_changes.py` validator.

Trust-root maintenance must be an isolated PR: do not combine approver/key/CODEOWNERS/workflow/validator changes with Feature source, design, task-plan, or G4 implementation changes. The validator requires a non-empty allowlist, public keys whose fingerprints match each configured approver, an active non-placeholder `.github/CODEOWNERS`, and explicit ownership rules for all protected governance script directories, templates, architecture/process/security/engineering standards, the trust anchor and `AGENTS.md`. For initial bootstrap, the environment's required reviewers are the out-of-band trust root because the GPG allowlist may not yet exist. This repository file cannot prove that the Environment's required-reviewer settings are actually configured; administrators must verify those settings in GitHub.

Feature G4 approval is a separate path: the G4 JSON and detached signature may be introduced in a dedicated approval PR, but they are verified using public keys from the base commit. They must already be on base before implementation changes are proposed. Once issued, the G4 approval artifact is immutable; create a new Feature revision/work item for materially changed scope rather than replacing an issued approval in place.


## G4 issuance preconditions are anchored on base

The dedicated G4 approval PR must not manufacture its own prerequisites. The base commit must already contain the Feature work item's `workflow.json`, `task-plan.json`, and traceability manifest; the base workflow must be `IMPLEMENTATION_READY` or `WAIT_G4`; G1, G2, and G3 must all be approved on base; and the base task plan must be in `review`. The task-plan scope digest and traceability path/scope must remain unchanged between the G3-reviewed base and the G4 approval head. A PR that only self-asserts these prerequisites in its proposed head is rejected. The signed approval is then merged to the protected base before any implementation PR.
