# Administrator authority

`administrators.sdn` pins the initial registry-owner personal GitHub account by
stable numeric ID. The workflow verifies both the server-supplied actor ID and
the current GitHub account/registry-owner IDs. Login names are not credentials.
The trusted adapter also pins registry repository ID `1477469937`, so a deleted
and recreated repository at the same textual location is not silently accepted.
This is authorization for an explicit proposal, not package signing authority.

The `registry-administration` environment permits deployment only from exactly
`main`; the workflow independently requires `refs/heads/main`. The initial
administrator is GitHub account ID `2378857` (currently displayed as
`ormastes`). Keep `main` protected and require a separate explicit
protected-branch review for workflow, trust, and namespace-binding changes.
An artifact proposal alone is never admission.

Environment reviewers and separation from the dispatching actor are configurable
policy. No additional reviewer account or mandatory environment self-review
restriction is configured for the initial rollout. Do not claim independent
multi-person approval from the initial single-administrator setup.

These remote environment and branch settings are not created by adding this
directory or YAML file. Recheck the exact-main environment restriction and
protected-branch review policy when deploying or migrating this workflow.
