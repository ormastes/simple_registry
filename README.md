<p align="center"><img src="https://raw.githubusercontent.com/ormastes/simple/release/1.0.0/assets/brand/simple-iceman.svg" width="72" alt="Simple"></p>

# Simple Registry

Governed admission records, policy and static metadata for Simple packages.

> Part of the [Simple](https://github.com/ormastes/simple) ecosystem ([simply](https://github.com/ormastes/simply)). The Simple repository pins this repo as its optional `registry/` submodule.

## Status

Development scaffold, not a deployed registry. No authenticated index, signing root, public install endpoint or publication service is enabled yet. The initial provider is GitHub, with publisher-owned release assets. Installed clients must use explicitly trusted metadata and never infer authority from a project-relative checkout.

Admission binds registry, namespace, name, semantic version and artifact variant to one immutable archive SHA-256.

## Layout

| Path | Contents |
|---|---|
| `namespaces/` | Admitted namespace records (`ormastes.sdn`) |
| `submissions/` | Registration submissions, one `<sha256>.sdn` per file |
| `trust/` | Administrator authority pins; see `trust/README.md` |
| `fixtures/` | Test fixtures |
| `docs/` | `public_registry_enablement.md` |
| `.github/scripts/` | Python intake/admission adapters and their unit tests |
| `.github/workflows/` | `registration-intake.yml`, `namespace-proposal.yml` |

## Registering a package

1. Prepare a record with `simple pkg register`, giving an explicit registry checkout and `--github-cli=FILE`.
2. Open a pull request against `main` that adds only the new `submissions/<sha256>.sdn` file.
3. The read-only intake job checks the canonical record, the exact Git blob and that the public repository owner matches the PR author. A pass qualifies the request for moderator review; it does not admit a namespace or release.

Only personal accounts and namespaces matching the GitHub login are supported. Organization delegation needs a separate policy. Registry infrastructure changes follow administrator review (`Trusted namespace proposal` workflow, restricted to `main`).

`.github/scripts/release_submission_intake.py` is a read-only release-submission review adapter and is not connected to any workflow yet. Before connecting it, provision a qualified Linux native Simple reviewer and the GitHub CLI with pinned SHA-256s, and run it only from trusted base infrastructure with read-only tokens; it must never check out or execute PR code. Public submissions must never execute publisher code in a signing job (see `docs/public_registry_enablement.md`).

## Testing

```sh
python3 -m unittest discover -s .github/scripts -p 'test_*.py'
```

## License

No LICENSE file is present in this repository yet.
