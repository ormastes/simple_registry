"""Read-only trusted GitHub adapter. Produces a proposal, never registry admission."""

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from registration_intake import REGISTRY_REPO, check_owner, github_get, registration_request

REGISTRY_GITHUB_ID = 1477469937
SHA = re.compile(r"[a-f0-9]{40}", re.ASCII)
DIGEST = re.compile(r"[a-f0-9]{64}", re.ASCII)
ADMIN = re.compile(
    r"registry_admin github:\n    account_id: ([1-9][0-9]{0,18})\n"
    r"    role: namespace_administrator\n", re.ASCII,
)


def administrator_id(path):
    raw = Path(path).read_text(encoding="ascii")
    data = "\n".join(line for line in raw.splitlines() if not line.startswith("#")) + "\n"
    match = ADMIN.fullmatch(data)
    if not match:
        raise ValueError("Invalid trusted administrator binding")
    return int(match[1])


def authorize(context, administrator):
    if context["ref"] != "refs/heads/main" or not SHA.fullmatch(context["base_sha"]):
        raise ValueError("Namespace proposals run only from a trusted main revision")
    if str(administrator) != context["actor_id"]:
        raise ValueError("The workflow actor is not the configured stable administrator ID")
    actor = context["actor"]
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", actor, re.ASCII):
        raise ValueError("Invalid GitHub workflow actor")
    identity = github_get(f"users/{actor}")
    registry = github_get(f"repos/{REGISTRY_REPO}")
    if (identity["type"] != "User" or identity["id"] != administrator
            or registry["owner"]["id"] != administrator
            or registry["id"] != REGISTRY_GITHUB_ID):
        raise ValueError("GitHub did not verify the current registry-owner administrator")


def main_revision(expected):
    if github_get(f"repos/{REGISTRY_REPO}/git/ref/heads/main")["object"]["sha"] != expected:
        raise ValueError("Trusted main revision changed; rerun from the new main")


def proposal(event, context, administrator):
    if event["repository"]["full_name"] != REGISTRY_REPO:
        raise ValueError("Wrong registry repository")
    inputs = event["inputs"]
    number = inputs["submission_pr"]
    head = inputs["submission_head"]
    digest = inputs["submission_sha256"]
    if not re.fullmatch(r"[1-9][0-9]{0,9}", number, re.ASCII) or not SHA.fullmatch(head) or not DIGEST.fullmatch(digest):
        raise ValueError("Invalid exact submission identity")
    authorize(context, administrator)
    base = context["base_sha"]
    main_revision(base)
    resource = f"repos/{REGISTRY_REPO}/pulls/{number}"
    pull = github_get(resource)
    if (pull["state"] != "closed" or pull["merged"] is not True or not pull["merged_at"]
            or pull["base"]["ref"] != "main" or pull["base"]["repo"]["full_name"] != REGISTRY_REPO
            or pull["head"]["sha"] != head or pull["changed_files"] != 1):
        raise ValueError("Registration must already be merged at the exact reviewed head")
    files = github_get(resource + "/files?per_page=2")
    if len(files) != 1 or files[0]["filename"] != f"submissions/{digest}.sdn":
        raise ValueError("Merged registration identity differs from the requested submission")
    request = registration_request(files[0])
    # Exact blob still present in the trusted current base; no PR checkout.
    stored = github_get(f"repos/{REGISTRY_REPO}/contents/submissions/{digest}.sdn?ref={base}")
    if (stored["type"] != "file" or stored["encoding"] != "base64"
            or stored["sha"] != files[0]["sha"] or stored["size"] > 4096):
        raise ValueError("Accepted submission blob is unavailable or differs from reviewed bytes")
    content = base64.b64decode(stored["content"], validate=False)
    if len(content) != stored["size"] or hashlib.sha256(content).hexdigest() != digest:
        raise ValueError("Accepted submission bytes do not match the exact identity")
    repository = github_get(f"repositories/{int(request[2])}")
    check_owner(request, pull["user"]["id"], repository)
    owner_id, repository_id, namespace, package, url = request.groups()
    path = f"namespaces/{namespace}.sdn"
    # Read only the trusted checkout. Existing bindings are not overwritten and
    # ownership transfers require a future explicit transaction contract.
    if Path(path).exists() or Path(path).is_symlink():
        raise ValueError("Namespace already bound; this workflow cannot replace or transfer it")
    record = (
        f'{{administrator_github_id: {administrator}, github_owner_id: {owner_id}, '
        f'github_repository_id: {repository_id}, namespace: {namespace}, '
        f'package_id: "@{namespace}/{package}", registry_id: simple.official, '
        f'repository: "{url}", schema: simple-registry-namespace/1, '
        f'submission_head: "{head}", submission_pr: {number}, '
        f'submission_sha256: "{digest}", trusted_base: "{base}"}}\n'
    )
    main_revision(base)
    return path, record


if __name__ == "__main__":
    try:
        event_path = Path(sys.argv[1])
        if event_path.stat().st_size > 1048576:
            raise ValueError("Workflow event exceeds its input bound")
        event = json.loads(event_path.read_text(encoding="utf-8"))
        context = {key: os.environ[value] for key, value in {
            "actor": "REGISTRY_ACTOR", "actor_id": "REGISTRY_ACTOR_ID",
            "base_sha": "REGISTRY_BASE_SHA", "ref": "REGISTRY_REF",
        }.items()}
        path, content = proposal(event, context, administrator_id("trust/administrators.sdn"))
        output = Path("proposal") / path
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="ascii", newline="\n") as stream:
            stream.write(content)
        print("Namespace proposal retained. Explicit protected-branch review is required; no namespace or release was admitted.")
    except ValueError as error:
        sys.exit(str(error))
    except (KeyError, TypeError, IndexError, OSError, subprocess.SubprocessError):
        sys.exit("Namespace proposal could not retrieve or verify trusted GitHub data")
