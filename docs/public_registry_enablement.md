# Public Registry Enablement Runbook

This runbook defines the mandatory prerequisites to transition `ormastes/simple_registry` (`registry.sdn`) from `status: development` and `public_install_enabled: false` to `public_install_enabled: true`.

> **Safety invariant:** Do **not** flip `public_install_enabled: false` to `true`, fabricate signing keys, or mark `@ormastes/*` split packages as admitted until every gate below is completed and reviewed through the protected `main` branch.

## Current Baseline

From [`registry.sdn`](../registry.sdn), [`namespaces/ormastes.sdn`](../namespaces/ormastes.sdn), and [`trust/administrators.sdn`](../trust/administrators.sdn):

- `registry.id`: `simple.official` (`protocol: 1`, `status: development`, `public_install_enabled: false`)
- `capabilities.signed_snapshot`: `false`
- `capabilities.publisher_authentication`: `false`
- `capabilities.moderation`: `false`
- `trust/administrators.sdn`: initial namespace administrator GitHub account ID `2378857` (`ormastes`), pinned registry repository ID `1477469937`
- `namespaces/ormastes.sdn`: single `simple-registry-namespace/1` binding for `@ormastes/greeting` (`github_owner_id: 2378857`, `github_repository_id: 1477678732`, `https://github.com/ormastes/simple-package-greeting`, `submission_pr: 2`)
- `.github/scripts/release_submission_intake.py`: disconnected read-only adapter (no workflow enabled yet)

## Gate 1: Offline Signing Root Key Ceremony & Signed Snapshots

1. **Generate offline root signing keys outside GitHub Actions.**
   - Never commit private keys, tokens, or signing credentials to this repository (see [`FILE.md`](../FILE.md)).
   - Store the offline root key in operator-controlled offline storage; only public verification trust material belongs under `trust/` via protected-branch review.
2. **Publish verifiable public trust material.**
   - Add the public root/snapshot verification keys and key-rotation metadata under `trust/`.
   - Ensure installed Simple clients verify snapshots strictly against explicitly trusted public keys rather than inferring authority from a project-relative checkout (see [`README.md`](../README.md)).
3. **Enable signed snapshot production (`capabilities.signed_snapshot: true`).**
   - Generate deterministic, signed static metadata snapshots for admitted namespace and package release records.
   - Keep `pull_request_target` submission intake jobs strictly unprivileged (`contents: read`, `pull-requests: read`); public submissions must never execute publisher code in a signing job.

## Gate 2: `simple pkg review-submission` Linux Native CLI Pin

`.github/scripts/release_submission_intake.py` delegates SDN parsing and `simple-registry-release-request/1` validation to the pinned native Simple CLI (`simple pkg review-submission`). Before wiring a workflow for `release-submissions/<request_id>.sdn`:

1. **Provision a qualified Linux native `simple` CLI binary.**
   - Build and qualify a **Linux native** (`x86_64-unknown-linux-gnu`) Simple CLI containing `simple pkg review-submission --request=... --namespace=... --github-cli=... --json` with immutable producer lineage and recorded SHA-256.
   - Windows mock evidence does not qualify Linux (`ubuntu-latest`) workflow execution, and neither the Rust bootstrap seed nor an unqualified source runner is an acceptable fallback.
2. **Pin both native executables by absolute path and SHA-256.**
   - `.github/scripts/release_submission_intake.py` enforces `pinned_native()` (regular non-reparse ELF binary, exact SHA-256 match) for both `--reviewer` (`simple`) and `--github-cli` (`gh`):
     ```text
     python3 .github/scripts/release_submission_intake.py /absolute/event.json \
       --namespace=ormastes \
       --reviewer=/absolute/admitted/simple --reviewer-sha256=<64hex> \
       --github-cli=/absolute/pinned/gh --github-sha256=<64hex>
     ```
3. **Verify the required native JSON report fields on Linux.**
   - Confirm `status == "review_inputs_valid"`, `authority == "review_only_not_admitted"`, `publisher_authorship_verified == false`, `registry == "simple.official"`, `@<namespace>/...` package prefix, exact `request_id`, `archive_sha256`, `archive_length >= 18`, positive `github_owner_id` and `github_repository_id`, canonical `https://github.com/...` `repository`, and bounded `evidence_needed`.
4. **Connect the read-only release intake workflow.**
   - Run only from the trusted `main` revision with `contents: read` and `pull-requests: read`, explicit `--namespace=NAME` dispatch/routing (never inferred from request SDN), and post-review head/base drift rechecks.

## Gate 3: Admission of `@ormastes/*` Split Packages (Pilot: `@ormastes/simple-payment`)

All 8 split ecosystem repositories live under `github_owner_id: 2378857` (`ormastes`) and align with the namespace owner in `namespaces/ormastes.sdn`. See [`fixtures/ormastes_split_repos.sdn`](../fixtures/ormastes_split_repos.sdn) and run:

```text
python3 .github/scripts/check_split_repo_alignment.py
```

(Pass `--live` with read-only `gh` auth to also verify live GitHub repository IDs, public visibility, and owner ID `2378857`.)

### Split Ecosystem Alignment Summary

| Order | Package ID (Target) | Canonical Repository | GitHub Repo ID | Registration Regex Compatible | Current Admission State |
|---|---|---|---|---|---|
| 1 (Pilot) | `@ormastes/simple-payment` | `https://github.com/ormastes/simple-payment` | `1259246271` | `true` | `pending_admission` |
| 2 | `@ormastes/simple-restaurant` | `https://github.com/ormastes/simple-restaurant` | `1259271287` | `true` | `pending_admission` |
| 3 | `@ormastes/simple-erp` | `https://github.com/ormastes/simple-erp` | `1287885596` | `true` | `pending_admission` |
| 4 | `@ormastes/simple-browser` | `https://github.com/ormastes/simple-browser` | `1261840319` | `true` | `pending_admission` |
| 5 | `@ormastes/simple-caret-suite` | `https://github.com/ormastes/simple-caret-suite` | `1498653844` | `true` | `pending_admission` |
| 6 | `@ormastes/simple-ide` | `https://github.com/ormastes/simple-ide` | `1259245569` | `true` | `pending_admission` |
| 7 | `@ormastes/simple-os` | `https://github.com/ormastes/simple-os` | `1199045408` | `true` | `pending_admission` |
| 8 | `@ormastes/simple.nvim` | `https://github.com/ormastes/simple.nvim` | `1182160500` | `false` (contains `.`) | `pending_admission` |

### Required Admission Contract Updates Before Admitting `@ormastes/simple-payment`

1. **Multi-package namespace binding support:** `.github/scripts/namespace_admission.py` currently refuses if `namespaces/<namespace>.sdn` already exists (`Namespace already bound; this workflow cannot replace or transfer it`), and `namespaces/ormastes.sdn` currently binds only `@ormastes/greeting`. Before admitting `@ormastes/simple-payment` and the remaining split packages, extend the reviewed `namespaces/` or `packages/` binding contract so multiple verified `@ormastes/*` repositories under `github_owner_id: 2378857` can be admitted without overwriting `@ormastes/greeting`.
2. **Dotted package name handling (`simple.nvim`):** `.github/scripts/registration_intake.py` enforces `package_id: "@([a-z0-9][a-z0-9_-]{0,63})/([a-z0-9][a-z0-9_-]{0,63})"`, which rejects `.` in `simple.nvim`. Either explicitly allow `.` in package names (with matching client/SPM validation) or submit a hyphenated registry alias (`@ormastes/simple-nvim`) mapped to `https://github.com/ormastes/simple.nvim`.
3. **Pilot release admission (`@ormastes/simple-payment`):**
   - Merge canonical registration submission (`submissions/<sha256>.sdn`) for `ormastes/simple-payment` (`1259246271`).
   - Tag an immutable release on `ormastes/simple-payment` and publish its `.spk` archive + SHA-256 digest.
   - Submit `release-submissions/<request_id>.sdn` and pass `release_submission_intake.py` using the pinned Linux native `simple pkg review-submission`.
   - Record the admitted package release metadata and regenerate the signed snapshot.
4. **Repeat for the remaining 7 split repositories** (`simple-restaurant`, `simple-erp`, `simple-browser`, `simple-caret-suite`, `simple-ide`, `simple-os`, and `simple.nvim` once its naming rule is resolved).

## Gate 4: Flipping `public_install_enabled: true`

Only after Gates 1–3 are complete and verified via protected-branch review:

1. Update `registry.sdn`:
   - `status: active` (or agreed production status)
   - `public_install_enabled: true`
   - `capabilities.signed_snapshot: true`
2. Publish the signed static snapshot covering `@ormastes/greeting`, `@ormastes/simple-payment`, and any additionally admitted `@ormastes/*` packages.
3. Verify end-to-end client install with `spm` against the signed snapshot on a clean host without `--git` fallback.
