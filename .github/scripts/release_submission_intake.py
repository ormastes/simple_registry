"""Disconnected read-only release intake adapter; never admission or publication.

Native reviewer and GH installations must be operator-owned/stable for this run.
Namespace is selected explicitly from the reviewed PR base, never request SDN.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import threading

REGISTRY_REPO = "ormastes/simple_registry"
REGISTRY_ID = 1477469937
SHA = re.compile(r"[a-f0-9]{40}", re.ASCII)
DIGEST = re.compile(r"[a-f0-9]{64}", re.ASCII)
SCOPE = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}", re.ASCII)
REQUEST = re.compile(r"release-submissions/([a-f0-9]{64})\.sdn", re.ASCII)
REQUEST_MAX_BYTES = 2 * 1024 * 1024
CONTENTS_OBJECT_HEADER = "Accept: application/vnd.github.object+json"


def strict_json(raw):
    def invalid_constant(unused):
        raise ValueError("Non-JSON numeric constant")

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON field")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid_constant)


def bounded_run(command, maximum=4 * 1024 * 1024, timeout=30):
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
    buffers = [bytearray(), bytearray()]
    overflow = threading.Event()

    def drain(pipe, output):
        while True:
            block = pipe.read(8192)
            if not block:
                return
            if len(output) + len(block) > maximum:
                overflow.set()
                try:
                    process.kill()
                except OSError:
                    pass
                return
            output.extend(block)

    threads = [threading.Thread(target=drain, args=(pipe, output), daemon=True)
               for pipe, output in zip((process.stdout, process.stderr), buffers)]
    for thread in threads:
        thread.start()
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)
        raise ValueError("Bounded intake subprocess timed out") from None
    finally:
        for thread in threads:
            thread.join(timeout=5)
        process.stdout.close()
        process.stderr.close()
    if overflow.is_set() or any(thread.is_alive() for thread in threads):
        raise ValueError("Intake subprocess output bound exceeded")
    if process.returncode:
        raise ValueError("Intake subprocess refused the requested read-only operation")
    return bytes(buffers[0])


def pinned_native(path, expected):
    path = Path(path)
    if not path.is_absolute() or not DIGEST.fullmatch(expected):
        raise ValueError("Explicit absolute executable and SHA-256 required")
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or path.is_symlink() or getattr(info, "st_file_attributes", 0) & 1024:
        raise ValueError("Pinned executable must be a regular non-reparse native file")
    if info.st_size > 1024 * 1024 * 1024:
        raise ValueError("Executable exceeds installation profile")
    with path.open("rb") as source:
        magic = source.read(4)
        source.seek(0)
        observed = hashlib.file_digest(source, "sha256").hexdigest()
    after = path.lstat()
    if (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError("Pinned executable changed during verification")
    if observed != expected or not (magic.startswith(b"MZ") or magic == b"\x7fELF"):
        raise ValueError("Native executable digest or format differs from provisioned tool")
    return str(path)


def bounded_blob_size(record, maximum):
    size = record["size"]
    if type(size) is not int or not 0 <= size <= maximum:
        raise ValueError("Invalid bounded Git blob size")
    return size


def blob_bytes(record, maximum):
    size = bounded_blob_size(record, maximum)
    if record.get("encoding") != "base64":
        raise ValueError("Invalid bounded Git blob encoding")
    encoded = record["content"]
    if not isinstance(encoded, str) or len(encoded) > (maximum * 4 // 3) + 65536:
        raise ValueError("Encoded Git blob exceeds bound")
    data = base64.b64decode(encoded.replace("\n", ""), validate=True)
    if len(data) != size or not SHA.fullmatch(record["sha"]):
        raise ValueError("Git blob length/identity invalid")
    if hashlib.sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest() != record["sha"]:
        raise ValueError("Git blob bytes differ from provider identity")
    return data


def review_report(report, request_id, scope):
    if not isinstance(report, dict) or report.get("status") != "review_inputs_valid" or report.get("authority") != "review_only_not_admitted":
        raise ValueError("Native reviewer did not return the required pending-review state")
    if report.get("publisher_authorship_verified") is not False or report.get("request_id") != request_id:
        raise ValueError("Native review report differs from request identity or authority")
    if report.get("registry") != "simple.official" or not isinstance(report.get("package"), str) or not report["package"].startswith("@" + scope + "/"):
        raise ValueError("Native report differs from selected official namespace")
    if not DIGEST.fullmatch(report.get("archive_sha256", "")) or type(report.get("archive_length")) is not int or report["archive_length"] < 18:
        raise ValueError("Native report requires an exact archive identity")
    for key in ("github_owner_id", "github_repository_id"):
        if type(report.get(key)) is not int or report[key] < 1:
            raise ValueError("Native review must expose the independently observed stable publisher binding")
    pending = report.get("evidence_needed")
    if not isinstance(pending, list) or not pending or len(pending) > 32 or any(not isinstance(item, str) or not 0 < len(item) <= 256 for item in pending):
        raise ValueError("Native report must retain bounded pending admission evidence")
    if not re.fullmatch(r"https://github\.com/[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}", report.get("repository", ""), re.ASCII):
        raise ValueError("Native report requires canonical publisher repository")
    return report


def review_release(event, scope, reviewer, github, run=bounded_run):
    if not SCOPE.fullmatch(scope):
        raise ValueError("Explicit reviewed namespace scope required")
    requested = event["pull_request"]
    number = requested["number"]
    if event["repository"]["full_name"] != REGISTRY_REPO or event["repository"]["id"] != REGISTRY_ID or type(number) is not int or number < 1:
        raise ValueError("Wrong registry pull request identity")
    resource = f"repos/{REGISTRY_REPO}/pulls/{number}"

    def get(path, *headers):
        command = [github, "api", "--hostname", "github.com", "--method", "GET", path]
        for header in headers:
            command.extend(["--header", header])
        return strict_json(run(command))

    current = get(resource)

    def same_revision(pr):
        return (pr["state"] == "open" and pr["base"]["ref"] == "main" and pr["base"]["repo"]["id"] == REGISTRY_ID
                and pr["head"]["sha"] == requested["head"]["sha"] and pr["base"]["sha"] == requested["base"]["sha"])

    if not same_revision(current) or not SHA.fullmatch(current["head"]["sha"]) or not SHA.fullmatch(current["base"]["sha"]):
        raise ValueError("Pull request differs from exact requested base/head")
    files = get(resource + "/files?per_page=2")
    if current["changed_files"] != 1 or not isinstance(files, list) or len(files) != 1:
        raise ValueError("Release intake permits exactly one added request")
    entry = files[0]
    match = REQUEST.fullmatch(entry["filename"])
    if not match or entry["status"] != "added" or entry.get("previous_filename") is not None or not SHA.fullmatch(entry["sha"]):
        raise ValueError("Release request must be newly added under release-submissions/")
    request_id = match[1]
    # Resolve the path at pinned head, then read the exact blob by SHA. The
    # Contents object can omit base64 data for files above 1 MiB.
    content = get(f"repos/{REGISTRY_REPO}/contents/{entry['filename']}?ref={current['head']['sha']}", CONTENTS_OBJECT_HEADER)
    blob_sha = entry["sha"]
    if content.get("type") != "file" or content.get("path") != entry["filename"] or content.get("sha") != blob_sha:
        raise ValueError("Pinned-head submission path differs from reviewed Git blob")
    size = bounded_blob_size(content, REQUEST_MAX_BYTES)
    request_blob = get(f"repos/{REGISTRY_REPO}/git/blobs/{blob_sha}")
    if request_blob.get("sha") != blob_sha or bounded_blob_size(request_blob, REQUEST_MAX_BYTES) != size:
        raise ValueError("Git blob response differs from pinned-head submission metadata")
    request_bytes = blob_bytes(request_blob, REQUEST_MAX_BYTES)
    namespace_path = f"namespaces/{scope}.sdn"
    ledger = get(f"repos/{REGISTRY_REPO}/contents/{namespace_path}?ref={current['base']['sha']}")
    if ledger.get("type") != "file" or ledger.get("path") != namespace_path:
        raise ValueError("Missing independently reviewed base namespace")
    namespace_bytes = blob_bytes(ledger, 16384)
    with tempfile.TemporaryDirectory(prefix="registry-release-intake-") as directory:
        root = Path(directory)
        request_path, namespace_file = root / "request.sdn", root / "namespace.sdn"
        request_path.write_bytes(request_bytes)
        namespace_file.write_bytes(namespace_bytes)
        report = review_report(strict_json(run([reviewer, "pkg", "review-submission", "--request=" + str(request_path),
            "--namespace=" + str(namespace_file), "--github-cli=" + github, "--json"], maximum=1048576, timeout=60)), request_id, scope)
    publisher = get("repos/" + report["repository"].removeprefix("https://github.com/"))
    owner = publisher["owner"]
    author_id = current["user"]["id"]
    if (type(author_id) is not int or author_id < 1 or owner["type"] != "User" or owner["id"] != author_id
            or owner["id"] != report["github_owner_id"] or publisher["id"] != report["github_repository_id"]
            or publisher["html_url"] != report["repository"] or publisher["visibility"] != "public"):
        raise ValueError("PR author must be the current reviewed personal publisher owner")
    latest = get(resource)
    if not same_revision(latest) or latest["user"]["id"] != author_id:
        raise ValueError("Pull request changed during release review")
    return {"status": "review_inputs_valid", "request_id": request_id, "admission": "pending",
            "reviewed_head": current["head"]["sha"], "reviewed_base": current["base"]["sha"],
            "evidence_needed": report["evidence_needed"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("event", type=Path)
    parser.add_argument("--namespace", required=True)
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--reviewer-sha256", required=True)
    parser.add_argument("--github-cli", required=True)
    parser.add_argument("--github-sha256", required=True)
    options = parser.parse_args()
    reviewer = pinned_native(options.reviewer, options.reviewer_sha256)
    github = pinned_native(options.github_cli, options.github_sha256)
    with options.event.open("rb") as source:
        raw = source.read(1048577)
    if len(raw) > 1048576:
        raise ValueError("GitHub event exceeds bound")
    print(json.dumps(review_release(strict_json(raw), options.namespace, reviewer, github), sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, IndexError, OSError, RecursionError, subprocess.SubprocessError):
        raise SystemExit("Release intake refused invalid, stale or unavailable review inputs") from None
