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
Governed Simple package registry: admission records, policy, schemas, and static metadata
