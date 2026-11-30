# Simple Registry

Governed admission and static metadata for Simple packages. The initial provider
is GitHub-first with publisher-owned release assets. This repository is a
development scaffold, not a deployed registry: no authenticated index, signing
root, public installation endpoint, or publication service is enabled yet.

The Simple repository pins this source snapshot as its optional `registry/`
submodule. Installed clients must use explicitly trusted metadata, never infer
authority from a project-relative checkout.

Admission must bind registry, namespace, name, semantic version, and complete
artifact variant to one immutable archive SHA-256. Locations and moderation are
separate versioned records. Distribution `.spk` uses real tar/gzip and canonical
SDN metadata; native loader SPK1 remains a separate format.

Planned owned directories are `namespaces/`, `packages/`, `policy/`, `trust/`,
`config/`, `schemas/`, and `fixtures/`. They will be introduced with their actual
validated contracts, not empty success placeholders. Public data submissions
must never execute publisher code in a privileged signing job.

## GitHub registration intake

Prepare a record using `simple pkg register` with an explicit registry checkout
and `--github-cli=FILE`. Open a pull request against `main` containing only the
new `submissions/<sha256>.sdn` file. The read-only intake job checks the
canonical record, the exact Git blob, and the current public repository
ownership against the pull request author. It runs from the registry base
commit and uses the GitHub API to read the proposed file. A pass qualifies the
request for moderator review. Namespace admission and signed releases are
separate registry operations.

The current proposal path supports personal accounts and initial namespaces
that match the GitHub login. Organization delegation requires a separate
policy. Registry infrastructure changes follow administrator review.

## Release submission review adapter (disconnected)

`.github/scripts/release_submission_intake.py` is a read-only adapter, with no
workflow enabled. A future intake may accept exactly one newly added
`release-submissions/<request_id>.sdn`. This is the package client's canonical
`simple-registry-release-request/1` envelope. Its request ID hashes the canonical
proposal, not the raw envelope. Python never parses or regex-matches request SDN;
the pinned native Simple reviewer remains the only request/namespace validator.

The adapter checks the current registry PR against exact event head/base and
stable registry ID, resolves the full request path at that pinned head, and reads
up to 2 MiB by the verified Git blob SHA. Explicit `--namespace=NAME`
selects `namespaces/NAME.sdn` from the independently reviewed base revision; the
request cannot select its own namespace authority. Both files are staged only in
a private temporary directory for `simple pkg review-submission --json`.

The native report must retain `review_inputs_valid`, `review_only_not_admitted`,
unverified publisher authorship, exact request ID/archive identity, the selected
official namespace, pending evidence, and the independently observed positive
`github_owner_id` and `github_repository_id`. Missing report fields fail closed.
A separate GET must confirm that exact stable public personal repository and
owner, and the PR author's stable ID must equal that owner. Organization or
workflow delegation is deliberately unsupported. The final PR head/base and author
are rechecked; any drift refuses the result. No credentials appear in reports.

Prerequisites before connecting a workflow:

- Provision an admitted/qualified **Linux native** Simple package CLI containing
  the request reader, provider observation and stable-ID report fields. Record its
  immutable producer lineage and SHA-256. Windows mock evidence does not qualify
  Ubuntu execution, and neither Rust seed nor an unqualified source runner is a
  fallback. Qualify its actual bounded process/JSON/crypto/filesystem closure.
- Provision the operator-selected native GitHub CLI and pin its SHA-256 as well.
  Both executables must have absolute regular non-reparse paths and remain in an
  operator-owned stable installation for the entire run. Digest/format checking
  does not itself establish release admission or defend against a hostile actor
  replacing trusted executable ancestors during the invocation.
- Run from the trusted base infrastructure with read-only repository/PR token
  permissions; never check out or execute PR code, PR workflows or package hooks.
  Supply the namespace scope through trusted dispatch/registry routing, not a
  field interpreted from request SDN. Pin the adapter revision and initial PR
  event. No `pull_request_target` workflow is added by this change.

Example after those prerequisites are met:

```text
python3 .github/scripts/release_submission_intake.py /absolute/event.json --namespace=ormastes --reviewer=/absolute/admitted/simple --reviewer-sha256=<64hex> --github-cli=/absolute/pinned/gh --github-sha256=<64hex>
```

Subprocesses use argv without a shell, bounded stdout/stderr and finite deadlines.
GitHub operations use GET only; the reviewer has no mutation option. Output says
admission pending. Passing this adapter never creates an admission record, signs
a snapshot, uploads binaries, merges a PR or publishes a release. Requests such as
`simple.fixture/@fixture/stream-pack` cannot qualify against official namespace
bindings. Independently approved source/immutable-asset checks and actual byte,
runtime, policy and signing evidence remain required for release admission.

```text
python3 -m unittest discover -s .github/scripts -p test_release_submission_intake.py -v
```

Thirteen adapter tests passed, including the exact 2 MiB limit, path and blob
mismatches, final base drift, and subprocess deadlines. The Windows native
reviewer accepted a 1,048,577-byte request with a scoped GitHub mock. A live
read-only probe retrieved an existing 1,982,596-byte GitHub file through pinned
Contents metadata and the Git blob endpoint, then verified its exact blob SHA.
End-to-end Linux workflow qualification is pending.

## Trusted namespace proposal

An administrator can dispatch `Trusted namespace proposal` from `main` with
the exact merged registration PR, reviewed head SHA, and submission SHA256.
The read-only job uses only its trusted main checkout, verifies stable GitHub
account IDs, rechecks present repository ownership and exact accepted bytes,
and retains a data-only `namespace-proposal` artifact. It has no contents-write
credential and does not create a PR, merge, activate a namespace, or admit any
package release. An administrator must inspect the artifact and propose its
exact namespace record through the protected branch.

The `registry-administration` environment is restricted to exactly `main`;
separate protected-branch review is required to admit proposal data. Environment
reviewer separation is configurable, with no additional account configured in
the initial rollout. See [`trust/README.md`](trust/README.md). Run the local adapter
tests with `python3 -m unittest discover -s .github/scripts -p 'test_*.py'`.

Public intake runs for PRs touching `submissions/**` and deliberately rejects
anything other than one added canonical submission. Mixed submissions plus
workflow, trust, or other changes still run intake and fail its exact allowlist.
Governance-only PRs use the separate protected administrator-review lane.
Do not make the path-filtered intake check a universal required status for
governance-only PRs, where GitHub may leave a skipped check pending.

Bootstrap requires a deliberate maintenance window: the old workflow already
on `main` has no paths filter, so this governance-only update can still trigger
that old intake and be rejected. Handle the initial protected maintenance PR
explicitly without presenting an administrator override as successful intake
or weakening the submission validator. After this update lands, governance-only
PRs no longer trigger public intake. This change does not modify branch rules.
Governed Simple package registry: admission records, policy, schemas, and static metadata
