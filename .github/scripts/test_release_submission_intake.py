"""Controlled subprocess-boundary tests. No GitHub or native reviewer execution."""
import base64
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import release_submission_intake as intake


def blob(data, path):
    return dict(type="file", path=path, size=len(data), encoding="base64",
        content=base64.b64encode(data).decode(), sha=hashlib.sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest())


class ReleaseIntakeTests(unittest.TestCase):
    def setUp(self):
        self.request_id = "a" * 64
        self.filename = "release-submissions/" + self.request_id + ".sdn"
        self.head, self.base = "b" * 40, "c" * 40
        self.pr = dict(state="open", changed_files=1, user={"id": 2378857},
            head={"sha": self.head}, base={"sha": self.base, "ref": "main", "repo": {"id": intake.REGISTRY_ID}})
        self.event = dict(repository={"full_name": intake.REGISTRY_REPO, "id": intake.REGISTRY_ID},
            pull_request=dict(number=9, head={"sha": self.head}, base={"sha": self.base}))
        self.request_blob = blob(b"opaque SDN; only Simple may parse this", self.filename)
        self.namespace_blob = blob(b"trusted ledger bytes; only Simple parses SDN", "namespaces/ormastes.sdn")
        self.files = [dict(filename=self.filename, status="added", sha=self.request_blob["sha"])]
        self.report = dict(status="review_inputs_valid", authority="review_only_not_admitted", publisher_authorship_verified=False,
            request_id=self.request_id, registry="simple.official", package="@ormastes/greeting", archive_sha256="d" * 64,
            archive_length=18, github_owner_id=2378857, github_repository_id=1477678732,
            repository="https://github.com/ormastes/simple-package-greeting", evidence_needed=["current_moderation_and_admission"])
        self.publisher = dict(id=1477678732, owner={"id":2378857, "type":"User"}, visibility="public", html_url=self.report["repository"])
        self.calls = []
        self.pr_reads = 0
        self.changed_final = False

    def run_boundary(self, command, **unused):
        self.calls.append(command)
        if command[0] == "/trusted/simple":
            self.assertEqual(command[1:3], ["pkg", "review-submission"])
            request = Path(command[3].removeprefix("--request="))
            namespace = Path(command[4].removeprefix("--namespace="))
            self.assertEqual(request.read_bytes(), b"opaque SDN; only Simple may parse this")
            self.assertEqual(namespace.read_bytes(), b"trusted ledger bytes; only Simple parses SDN")
            return json.dumps(self.report).encode()
        self.assertEqual(command[:6], ["/trusted/gh", "api", "--hostname", "github.com", "--method", "GET"])
        resource = command[6]
        if resource == f"repos/{intake.REGISTRY_REPO}/pulls/9":
            self.pr_reads += 1
            value = copy.deepcopy(self.pr)
            if self.changed_final and self.pr_reads == 2:
                value["head"]["sha"] = "e" * 40
        elif resource.endswith("/files?per_page=2"):
            value = self.files
        elif resource == f"repos/{intake.REGISTRY_REPO}/contents/{self.filename}?ref={self.head}":
            value = self.request_blob
        elif resource == f"repos/{intake.REGISTRY_REPO}/contents/namespaces/ormastes.sdn?ref={self.base}":
            value = self.namespace_blob
        elif resource == "repos/ormastes/simple-package-greeting":
            value = self.publisher
        else:
            self.fail("Unexpected endpoint " + resource)
        return json.dumps(value).encode()

    def review(self):
        return intake.review_release(self.event, "ormastes", "/trusted/simple", "/trusted/gh", self.run_boundary)

    def test_exact_one_request_uses_private_pinned_base_data_and_pending_report(self):
        result = self.review()
        self.assertEqual(result["request_id"], self.request_id)
        self.assertEqual(result["admission"], "pending")
        self.assertEqual(self.pr_reads, 2)
        self.assertEqual(len([call for call in self.calls if call[0] == "/trusted/simple"]), 1)

    def test_changed_head_and_additional_files_refused(self):
        self.changed_final = True
        with self.assertRaises(ValueError): self.review()
        self.setUp()
        self.pr["changed_files"] = 2
        with self.assertRaises(ValueError): self.review()

    def test_filename_request_hash_mismatch_and_false_authority_refused(self):
        self.report["request_id"] = "f" * 64
        with self.assertRaises(ValueError): self.review()
        self.report["request_id"] = self.request_id
        self.report["publisher_authorship_verified"] = True
        with self.assertRaises(ValueError): self.review()

    def test_provider_owner_transfer_and_repo_identity_mismatch_refused(self):
        self.publisher["owner"]["id"] = 9
        self.pr["user"]["id"] = 9
        with self.assertRaises(ValueError): self.review()
        self.setUp()
        self.publisher["id"] = 9
        with self.assertRaises(ValueError): self.review()

    def test_corrupt_blob_and_unreviewed_namespace_refused(self):
        self.request_blob["content"] = base64.b64encode(b"changed").decode()
        with self.assertRaises(ValueError): self.review()
        self.assertFalse(any(call[0] == "/trusted/simple" for call in self.calls))
        with self.assertRaises(ValueError):
            intake.review_release(self.event, "../trust", "/trusted/simple", "/trusted/gh", self.run_boundary)

    def test_missing_stable_report_ids_and_wrong_namespace_refused(self):
        del self.report["github_owner_id"]
        with self.assertRaises(ValueError): self.review()
        self.setUp()
        self.report["package"] = "@other/greeting"
        with self.assertRaises(ValueError): self.review()

    def test_native_pin_and_duplicate_json(self):
        with tempfile.TemporaryDirectory() as root:
            binary = Path(root) / "native"
            binary.write_bytes(b"\x7fELFfixture-format-only-not-executed")
            digest = hashlib.sha256(binary.read_bytes()).hexdigest()
            self.assertEqual(intake.pinned_native(binary, digest), str(binary))
            with self.assertRaises(ValueError): intake.pinned_native(binary, "0" * 64)
        with self.assertRaises(ValueError): intake.strict_json('{"id":1,"id":2}')

    def test_real_bounded_subprocess_success_and_output_overflow(self):
        self.assertEqual(intake.bounded_run([sys.executable, "-c", "print('bounded')"], maximum=128), b"bounded\n" if sys.platform != "win32" else b"bounded\r\n")
        with self.assertRaises(ValueError):
            intake.bounded_run([sys.executable, "-c", "import sys;sys.stdout.write('x'*100000)"], maximum=128)


if __name__ == "__main__":
    unittest.main()
