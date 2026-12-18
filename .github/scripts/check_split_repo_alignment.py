"""Read-only validator confirming the 8 split ecosystem repos align with namespaces/ormastes.sdn."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from namespace_admission import administrator_id
from registration_intake import RECORD

EXPECTED_SPLIT_REPOS = (
    "simple-payment",
    "simple-restaurant",
    "simple-erp",
    "simple-browser",
    "simple-caret-suite",
    "simple-ide",
    "simple-os",
    "simple.nvim",
)

NAMESPACE_LINE = re.compile(
    r"\{administrator_github_id: ([1-9][0-9]{0,18}), "
    r"github_owner_id: ([1-9][0-9]{0,18}), "
    r"github_repository_id: ([1-9][0-9]{0,18}), "
    r"namespace: ([a-z0-9][a-z0-9_-]{0,63}), "
    r'package_id: "(@[a-z0-9][a-z0-9_-]{0,63}/[a-z0-9][a-z0-9._-]{0,63})", '
    r"registry_id: (simple\.official), "
    r'repository: "(https://github\.com/[A-Za-z0-9-]+/[A-Za-z0-9._-]+)", '
    r"schema: simple-registry-namespace/1, "
    r'submission_head: "[a-f0-9]{40}", '
    r"submission_pr: ([1-9][0-9]{0,9}), "
    r'submission_sha256: "[a-f0-9]{64}", '
    r'trusted_base: "[a-f0-9]{40}"\}\n',
    re.ASCII,
)

CHECKLIST_LINE = re.compile(
    r"\{admission_state: (pending_admission), "
    r"github_owner_id: ([1-9][0-9]{0,18}), "
    r"github_repository_id: ([1-9][0-9]{0,18}), "
    r"namespace: ([a-z0-9][a-z0-9_-]{0,63}), "
    r'package_id: "(@[a-z0-9][a-z0-9_-]{0,63}/[a-z0-9][a-z0-9._-]{0,63})", '
    r"pilot_order: ([1-9][0-9]{0,2}), "
    r"registration_regex_compatible: (true|false), "
    r"registry_id: (simple\.official), "
    r'repo_name: "([A-Za-z0-9._-]+)", '
    r'repository: "(https://github\.com/[A-Za-z0-9-]+/[A-Za-z0-9._-]+)", '
    r"schema: simple-registry-split-repo-checklist/1\}",
    re.ASCII,
)


def parse_registry_state(path):
    raw = Path(path).read_text(encoding="ascii")
    fields = {}
    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.endswith(":"):
            continue
        if ":" in stripped:
            key, value = stripped.split(":", 1)
            fields[key.strip()] = value.strip()
    if fields.get("id") != "simple.official":
        raise ValueError("Unexpected registry.id in registry.sdn")
    if fields.get("status") != "development":
        raise ValueError("Expected development status before public enablement")
    if fields.get("public_install_enabled") != "false":
        raise ValueError("public_install_enabled must remain false until enablement prerequisites are met")
    if fields.get("signed_snapshot") != "false":
        raise ValueError("signed_snapshot must remain false until signing root ceremony completes")
    return fields


def parse_namespace_binding(path):
    raw = Path(path).read_text(encoding="ascii")
    match = NAMESPACE_LINE.fullmatch(raw)
    if not match:
        raise ValueError(f"Invalid namespace binding format in {path}")
    return {
        "administrator_github_id": int(match[1]),
        "github_owner_id": int(match[2]),
        "github_repository_id": int(match[3]),
        "namespace": match[4],
        "package_id": match[5],
        "registry_id": match[6],
        "repository": match[7],
        "submission_pr": int(match[8]),
    }


def parse_split_checklist(path):
    raw = Path(path).read_text(encoding="ascii")
    entries = []
    for lineno, line in enumerate(raw.splitlines(), start=1):
        if not line or line.startswith("#"):
            continue
        match = CHECKLIST_LINE.fullmatch(line)
        if not match:
            raise ValueError(f"Malformed split repo checklist line {lineno} in {path}")
        entries.append({
            "admission_state": match[1],
            "github_owner_id": int(match[2]),
            "github_repository_id": int(match[3]),
            "namespace": match[4],
            "package_id": match[5],
            "pilot_order": int(match[6]),
            "registration_regex_compatible": match[7] == "true",
            "registry_id": match[8],
            "repo_name": match[9],
            "repository": match[10],
        })
    return entries


def _is_registration_compatible(entry):
    synthetic_request = (
        f'{{github_owner_id: {entry["github_owner_id"]}, '
        f'github_repository_id: {entry["github_repository_id"]}, '
        f'package_id: "{entry["package_id"]}", '
        f'registry_id: {entry["registry_id"]}, '
        f'repository: "{entry["repository"]}", '
        f'schema: simple-registry-github-registration/1}}\n'
    )
    return RECORD.fullmatch(synthetic_request) is not None


def _gh_get(resource):
    return json.loads(subprocess.check_output(
        ["gh", "api", "--hostname", "github.com", "--method", "GET", resource],
        timeout=20,
    ))


def validate_alignment(root, live=False, fetcher=_gh_get):
    root = Path(root)
    parse_registry_state(root / "registry.sdn")
    admin_id = administrator_id(root / "trust" / "administrators.sdn")
    binding = parse_namespace_binding(root / "namespaces" / "ormastes.sdn")
    if binding["administrator_github_id"] != admin_id or binding["github_owner_id"] != admin_id:
        raise ValueError("Namespace binding owner/admin ID diverges from trust/administrators.sdn")
    if binding["namespace"] != "ormastes":
        raise ValueError("Expected namespace 'ormastes' in namespaces/ormastes.sdn")

    entries = parse_split_checklist(root / "fixtures" / "ormastes_split_repos.sdn")
    if len(entries) != len(EXPECTED_SPLIT_REPOS):
        raise ValueError(f"Expected {len(EXPECTED_SPLIT_REPOS)} split repos, found {len(entries)}")

    seen_names = set()
    seen_repo_ids = {binding["github_repository_id"]}
    seen_orders = set()

    for entry in entries:
        repo_name = entry["repo_name"]
        if repo_name in seen_names:
            raise ValueError(f"Duplicate split repository entry: {repo_name}")
        seen_names.add(repo_name)

        if entry["pilot_order"] in seen_orders:
            raise ValueError(f"Duplicate pilot_order: {entry['pilot_order']}")
        seen_orders.add(entry["pilot_order"])

        if entry["namespace"] != binding["namespace"]:
            raise ValueError(f"{repo_name}: namespace mismatch ({entry['namespace']} != {binding['namespace']})")
        if entry["github_owner_id"] != binding["github_owner_id"]:
            raise ValueError(f"{repo_name}: owner ID {entry['github_owner_id']} != {binding['github_owner_id']}")
        if entry["registry_id"] != binding["registry_id"]:
            raise ValueError(f"{repo_name}: registry_id mismatch")
        if entry["github_repository_id"] in seen_repo_ids:
            raise ValueError(f"{repo_name}: duplicate or colliding github_repository_id {entry['github_repository_id']}")
        seen_repo_ids.add(entry["github_repository_id"])

        expected_url = f"https://github.com/{binding['namespace']}/{repo_name}"
        if entry["repository"] != expected_url:
            raise ValueError(f"{repo_name}: repository {entry['repository']} != {expected_url}")
        expected_pkg = f"@{binding['namespace']}/{repo_name}"
        if entry["package_id"] != expected_pkg:
            raise ValueError(f"{repo_name}: package_id {entry['package_id']} != {expected_pkg}")

        actual_compat = _is_registration_compatible(entry)
        if entry["registration_regex_compatible"] != actual_compat:
            raise ValueError(
                f"{repo_name}: registration_regex_compatible={entry['registration_regex_compatible']} "
                f"does not match registration_intake.RECORD ({actual_compat})"
            )

        if live:
            info = fetcher(f"repos/{binding['namespace']}/{repo_name}")
            if info["id"] != entry["github_repository_id"]:
                raise ValueError(f"{repo_name}: live repo id {info['id']} != {entry['github_repository_id']}")
            if info["owner"]["id"] != binding["github_owner_id"] or info["owner"]["type"] != "User":
                raise ValueError(f"{repo_name}: live owner mismatch")
            if info["owner"]["login"].lower() != binding["namespace"]:
                raise ValueError(f"{repo_name}: live owner login mismatch")
            if info["visibility"] != "public" or info["html_url"] != entry["repository"]:
                raise ValueError(f"{repo_name}: live visibility or URL mismatch")

    if seen_names != set(EXPECTED_SPLIT_REPOS):
        raise ValueError(f"Split repo set mismatch: {sorted(seen_names)} != {sorted(EXPECTED_SPLIT_REPOS)}")
    if entries[0]["package_id"] != "@ormastes/simple-payment":
        raise ValueError("Expected @ormastes/simple-payment as pilot_order 1")
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--live", action="store_true", help="Also verify live GitHub repository IDs via gh api GET")
    args = parser.parse_args()
    entries = validate_alignment(args.root, live=args.live)
    mode = "offline+live" if args.live else "offline"
    print(f"PASS ({mode}): verified {len(entries)} split repo entries aligned with namespaces/ormastes.sdn (pilot: {entries[0]['package_id']})")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
