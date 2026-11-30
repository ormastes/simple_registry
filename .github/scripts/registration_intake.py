"""GitHub adapter for one canonical registration request. It cannot admit a release."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

REGISTRY_REPO = "ormastes/simple_registry"
SUBMISSION = re.compile(r"submissions/([a-f0-9]{64})\.sdn", re.ASCII)
PATCH_HEADER = "@@ -0,0 +1 @@\n+"
RECORD = re.compile(
    r"\{github_owner_id: ([1-9][0-9]{0,18}), github_repository_id: ([1-9][0-9]{0,18}), "
    r'package_id: "@([a-z0-9][a-z0-9_-]{0,63})/([a-z0-9][a-z0-9_-]{0,63})", '
    r'registry_id: simple\.official, repository: "(https://github\.com/[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100})", '
    r"schema: simple-registry-github-registration/1\}\n",
    re.ASCII,
)


def registration_request(entry):
    path = SUBMISSION.fullmatch(entry.get("filename", ""))
    if not path or entry.get("status") != "added" or entry.get("previous_filename") is not None:
        raise ValueError("Registration must add one submission file under submissions/")
    patch = entry.get("patch", "")
    if len(patch) > 4096 or not patch.startswith(PATCH_HEADER):
        raise ValueError("Registration must contain a canonical one-line SDN record")
    data = patch[len(PATCH_HEADER):].removesuffix("\n") + "\n"
    record = RECORD.fullmatch(data)
    if not record:
        raise ValueError("Registration does not conform to the canonical GitHub request schema")
    content = data.encode("ascii")
    if hashlib.sha256(content).hexdigest() != path[1]:
        raise ValueError("Submission filename does not match the SHA-256 of its bytes")
    blob = f"blob {len(content)}\0".encode("ascii") + content
    if hashlib.sha1(blob, usedforsecurity=False).hexdigest() != entry.get("sha"):
        raise ValueError("Submission patch does not match the GitHub blob identity")
    return record


def check_owner(request, author_id, repository):
    owner_id, repository_id, namespace, _, url = request.groups()
    owner = repository["owner"]
    if int(repository_id) != repository["id"] or url != repository["html_url"] or repository["visibility"] != "public":
        raise ValueError("The submission does not identify the current public GitHub repository")
    if owner["type"] != "User" or int(owner_id) != owner["id"] or owner["id"] != author_id:
        raise ValueError("The pull request author must be the current personal repository owner")
    if namespace != owner["login"].lower():
        raise ValueError("The initial namespace must match the current GitHub owner login")


def github_get(resource):
    return json.loads(subprocess.run(
        ["gh", "api", "--hostname", "github.com", "--method", "GET", resource],
        capture_output=True, check=True, timeout=20,
    ).stdout)


def review_registration(event):
    requested = event["pull_request"]
    number = requested["number"]
    if event["repository"]["full_name"] != REGISTRY_REPO or not isinstance(number, int) or number < 1:
        raise ValueError("Invalid registry pull request identity")
    resource = f"repos/{REGISTRY_REPO}/pulls/{number}"
    current = github_get(resource)
    if (current["state"] != "open" or current["base"]["ref"] != "main"
            or current["head"]["sha"] != requested["head"]["sha"]
            or current["base"]["sha"] != requested["base"]["sha"]):
        raise ValueError("Registry pull request changed since this review started")
    files = github_get(resource + "/files?per_page=2")
    if current["changed_files"] != 1 or len(files) != 1:
        raise ValueError("Registration must add exactly one submission file")
    request = registration_request(files[0])
    repository = github_get(f"repositories/{int(request[2])}")
    check_owner(request, current["user"]["id"], repository)
    latest = github_get(resource)
    if (latest["state"] != "open" or latest["head"]["sha"] != current["head"]["sha"]
            or latest["base"]["sha"] != current["base"]["sha"]):
        raise ValueError("Registry pull request changed during review")


if __name__ == "__main__":
    try:
        review_registration(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    except ValueError as error:
        if isinstance(error, json.JSONDecodeError):
            sys.exit("Registry intake could not decode GitHub data")
        sys.exit(str(error))
    except (KeyError, TypeError, IndexError, OSError, subprocess.SubprocessError):
        sys.exit("Registry intake could not retrieve or verify GitHub data")
    print("Registration intake passed for the reviewed commit. Registry admission is pending.")
