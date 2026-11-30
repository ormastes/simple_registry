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
