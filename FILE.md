# Registry ownership

This repository owns governed package admission data, namespace bindings,
moderation decisions, public trust material, schemas, and deployment configuration.
Simple owns the package client and shared algorithms. Package binaries remain in
publisher-owned immutable release assets.

`registry.sdn` is the checkout canary and development descriptor. `README.md`
describes rollout status. No private keys, credentials, or package binaries belong
here. Public registration pull requests may add one canonical
`submissions/<sha256>.sdn` file. The trusted registry code in
`.github/workflows/` and `.github/scripts/` checks that pull request data.
Workflow, policy, and trust changes require administrator authority.

`trust/administrators.sdn` binds the initial owner by stable GitHub account ID.
`namespace-proposal.yml` and `namespace_admission.py` generate reviewed-data
proposals with read-only credentials; they never activate a namespace.
`namespaces/` owns separately reviewed immutable initial namespace bindings.
`proposal/` is ephemeral workflow output, not admission source or committed data.

`release_submission_intake.py` and its focused test own disconnected read-only
release request intake. Its proposed contribution path is
`release-submissions/<request_id>.sdn`; request ID hashes the canonical proposal,
not raw envelope bytes. No workflow consumes that path until a qualified pinned
Linux native reviewer and GitHub CLI are provisioned by the administrator.

`doc/08_tracking/` holds the planned features, bugs and todos of this repository.
It is not admission data.
