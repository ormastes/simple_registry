import base64
import copy
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from namespace_admission import administrator_id, proposal
from test_registration_intake import REQUEST, REPOSITORY, file_entry


class NamespaceProposalTest(unittest.TestCase):
    def setUp(self):
        self.admin = 2378857
        self.head = "a" * 40
        self.base = "b" * 40
        self.digest = hashlib.sha256(REQUEST).hexdigest()
        self.event = {"repository": {"full_name": "ormastes/simple_registry"}, "inputs": {
            "submission_pr": "5", "submission_head": self.head, "submission_sha256": self.digest,
        }}
        self.context = {"actor": "RenamedAdmin", "actor_id": str(self.admin),
                        "base_sha": self.base, "ref": "refs/heads/main"}
        self.pull = {"state": "closed", "merged": True, "merged_at": "2026-11-30T00:00:00Z",
                     "base": {"ref": "main", "repo": {"full_name": "ormastes/simple_registry"}},
                     "head": {"sha": self.head}, "changed_files": 1, "user": {"id": 20}}
        self.files = [file_entry()]
        self.stored = {"type": "file", "encoding": "base64", "sha": self.files[0]["sha"],
                       "size": len(REQUEST), "content": base64.b64encode(REQUEST).decode("ascii")}
        self.repository = copy.deepcopy(REPOSITORY)
        self.revision_reads = 0
        self.advance_main = False

    def api(self, resource):
        prefix = "repos/ormastes/simple_registry"
        if resource == "users/RenamedAdmin":
            return {"id": self.admin, "type": "User"}
        if resource == prefix:
            return {"id": 1477469937, "owner": {"id": self.admin}}
        if resource == prefix + "/git/ref/heads/main":
            self.revision_reads += 1
            revision = "c" * 40 if self.advance_main and self.revision_reads > 1 else self.base
            return {"object": {"sha": revision}}
        if resource == prefix + "/pulls/5":
            return self.pull
        if resource == prefix + "/pulls/5/files?per_page=2":
            return self.files
        if resource == prefix + f"/contents/submissions/{self.digest}.sdn?ref={self.base}":
            return self.stored
        if resource == "repositories/70":
            return self.repository
        raise AssertionError("Unexpected API request " + resource)

    def run_proposal(self, existing=False):
        with patch("namespace_admission.github_get", side_effect=self.api), \
                patch("namespace_admission.Path.exists", return_value=existing), \
                patch("namespace_admission.Path.is_symlink", return_value=False):
            return proposal(self.event, self.context, self.admin)

    def test_proposes_exact_merged_submission_for_verified_stable_admin(self):
        path, record = self.run_proposal()
        self.assertEqual(path, "namespaces/alice.sdn")
        self.assertIn("administrator_github_id: 2378857", record)
        self.assertIn("github_owner_id: 20", record)
        self.assertIn(f'submission_sha256: "{self.digest}"', record)
        self.assertIn(f'trusted_base: "{self.base}"', record)
        self.assertEqual(self.revision_reads, 2)

    def test_does_not_authorize_by_login_string_or_untrusted_dispatch_branch(self):
        for changes in ({"actor_id": "21"}, {"ref": "refs/heads/work/untrusted"}):
            with self.subTest(changes=changes):
                previous = dict(self.context)
                self.context.update(changes)
                with self.assertRaises(ValueError):
                    self.run_proposal()
                self.context = previous

    def test_rejects_login_rebinding_and_registry_owner_transfer(self):
        for replies in (({"id": 21, "type": "User"}, {"id": 1477469937, "owner": {"id": self.admin}}),
                        ({"id": self.admin, "type": "User"}, {"id": 1477469937, "owner": {"id": 21}}),
                        ({"id": self.admin, "type": "User"}, {"id": 999, "owner": {"id": self.admin}})):
            with self.subTest(replies=replies), patch("namespace_admission.github_get", side_effect=replies):
                with self.assertRaisesRegex(ValueError, "did not verify"):
                    proposal(self.event, self.context, self.admin)

    def test_rejects_unmerged_or_changed_submission_head(self):
        for field, value in (("merged", False), ("head", {"sha": "c" * 40}), ("changed_files", 2)):
            with self.subTest(field=field):
                previous = copy.deepcopy(self.pull)
                self.pull[field] = value
                with self.assertRaisesRegex(ValueError, "already be merged"):
                    self.run_proposal()
                self.pull = previous

    def test_rejects_workflow_or_extra_files_in_registration(self):
        self.files[0]["filename"] = ".github/workflows/evil.yml"
        with self.assertRaisesRegex(ValueError, "identity differs"):
            self.run_proposal()

    def test_rejects_current_submission_bytes_that_differ_from_reviewed_identity(self):
        self.stored["content"] = base64.b64encode(REQUEST.replace(b"Alice", b"Other")).decode("ascii")
        with self.assertRaisesRegex(ValueError, "bytes do not match"):
            self.run_proposal()

    def test_rejects_repository_transfer_after_intake(self):
        self.repository["owner"]["id"] = 21
        with self.assertRaisesRegex(ValueError, "current personal repository owner"):
            self.run_proposal()

    def test_cannot_replace_or_transfer_an_existing_namespace(self):
        with self.assertRaisesRegex(ValueError, "already bound"):
            self.run_proposal(existing=True)

    def test_refuses_stale_main_after_validation(self):
        self.advance_main = True
        with self.assertRaisesRegex(ValueError, "revision changed"):
            self.run_proposal()

    def test_administrator_configuration_is_exact_stable_id_data(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "administrators.sdn"
            path.write_text("# public stable identity\nregistry_admin github:\n    account_id: 2378857\n    role: namespace_administrator\n", encoding="ascii")
            self.assertEqual(administrator_id(path), self.admin)
            path.write_text("registry_admin github:\n    account_id: ormastes\n    role: namespace_administrator\n", encoding="ascii")
            with self.assertRaises(ValueError):
                administrator_id(path)


if __name__ == "__main__":
    unittest.main()
