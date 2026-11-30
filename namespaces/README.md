# Namespace bindings

An initial binding is a separately reviewed `simple-registry-namespace/1` SDN
record. A registration submission and its passing intake are not namespace
admission. A namespace proposal artifact is also unadmitted until its exact data
is reviewed and merged through the protected registry branch.

Bindings preserve the stable GitHub owner and repository IDs, exact merged
submission SHA256, reviewed PR/head, administrator stable ID, and trusted base.
Renaming a login cannot transfer a binding. Existing names cannot be replaced
or transferred by the initial-proposal workflow. Package release admission,
artifact digests, signed snapshots, and public installs remain separate gates.
